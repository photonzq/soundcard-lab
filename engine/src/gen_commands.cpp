#include "gen_commands.h"

#include "playback.h"

#include <cmath>
#include <cstdlib>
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
        q->phase[t] = 0.0;
        q->amplitude[t] = 0.0;
        q->mask[t] = 0;
        ToneReference* r = &q->tone_ref[t];
        r->seq.store(0, std::memory_order_relaxed);
        r->playing = 0;
        r->index0 = r->phase0 = r->step = 0;
    }
    for (int& slot : q->slot_source) slot = -1;
    for (ToneReference& r : q->source_ref) {
        r.seq.store(0, std::memory_order_relaxed);
        r.playing = 0;
        r.index0 = r.phase0 = r.step = 0;
    }
    for (auto& row : q->mod_ref)
        for (ToneReference& r : row) {
            r.seq.store(0, std::memory_order_relaxed);
            r.playing = 0;
            r.index0 = r.phase0 = r.step = 0;
        }
    for (GenFilter*& f : q->filter) f = nullptr;
    q->applied_index.store(0, std::memory_order_relaxed);
    q->slot_playing.store(0, std::memory_order_relaxed);
    q->stop_seen.store(0, std::memory_order_relaxed);
    q->dropped.store(0, std::memory_order_relaxed);
    q->dropped_by_stop.store(0, std::memory_order_relaxed);
    q->post_stop = 0;
    gen_commands_forget_posted(q);
    q->fra_ticket.store(0, std::memory_order_relaxed);
    q->fra_start.store(UINT64_MAX, std::memory_order_relaxed);
    std::memset(q->retire, 0, sizeof(q->retire));
    q->retire_head.store(0, std::memory_order_relaxed);
    q->retire_tail.store(0, std::memory_order_relaxed);
}

void gen_commands_accept(GenCommandQueue* q) { q->post_stop = q->stop_seen.load(std::memory_order_acquire); }

uint32_t gen_commands_playing(const GenCommandQueue* q) {
    // tail first: the render thread stores slot_playing before it moves tail, so a change found applied here is
    // in the bits read after it
    const uint64_t tail = q->tail.load(std::memory_order_acquire);
    uint32_t bits = q->slot_playing.load(std::memory_order_acquire);
    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) {
        if (q->posted_at[k] <= tail) continue;  // applied (or nothing posted)
        if (q->posted_on[k]) bits |= 1u << k;
        else bits &= ~(1u << k);
    }
    return bits;
}

void gen_commands_forget_posted(GenCommandQueue* q) {
    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) {
        q->posted_at[k] = 0;
        q->posted_on[k] = false;
    }
    for (uint32_t t = 0; t < kMaxTones; ++t) {
        q->posted_tone_at[t] = 0;
        q->posted_tone_on[t] = false;
    }
}

uint32_t gen_commands_tones_playing(GenCommandQueue* q) {
    const uint64_t tail = q->tail.load(std::memory_order_acquire);  // first, as in gen_commands_playing
    uint32_t bits = 0;
    for (uint32_t t = 0; t < kMaxTones; ++t) {
        uint64_t i0 = 0, p0 = 0, step = 0;
        bool on = gen_commands_tone_reference(q, t, &i0, &p0, &step);
        if (q->posted_tone_at[t] > tail) on = q->posted_tone_on[t];
        if (on) bits |= 1u << t;
    }
    return bits;
}

bool gen_commands_post(GenCommandQueue* q, const GenCommand* c) {
    uint64_t h = q->head.load(std::memory_order_relaxed);
    if (h - q->tail.load(std::memory_order_acquire) >= kGenQueue) return false;
    q->items[h & (kGenQueue - 1)] = *c;
    q->items[h & (kGenQueue - 1)].stop_gen = q->post_stop;
    if ((c->kind == GC_SOURCE_SET || c->kind == GC_SOURCE_OFF) && c->tone < kMaxSourceSlots) {  // RACE-4
        q->posted_at[c->tone] = h + 1;
        q->posted_on[c->tone] = c->kind == GC_SOURCE_SET;
    }
    if ((c->kind == GC_TONE_SET || c->kind == GC_TONE_OFF) && c->tone < kMaxTones) {  // RACE-5
        q->posted_tone_at[c->tone] = h + 1;
        q->posted_tone_on[c->tone] = c->kind == GC_TONE_SET;
    }
    q->head.store(h + 1, std::memory_order_release);
    return true;
}

// A stream's view loses the source as a user (playback.h); called once, wherever the source's memory is handed back.
static void drop_play(Source* s) {
    if (s->kind == SRC_STREAM && s->play != nullptr) s->play->users.fetch_sub(1, std::memory_order_acq_rel);
    s->play = nullptr;
}

bool gen_hold_multitone(double* amps, uint32_t n, double limit, double* before, double* after) {
    double sum = 0.0;
    for (uint32_t i = 0; i < n; ++i)
        if (amps[i] > 0.0) sum += amps[i];
    *before = sum;
    if (sum > limit) {
        for (uint32_t i = 0; i < n; ++i)
            if (amps[i] > 0.0) amps[i] *= limit / sum;
        sum = limit;
    }
    *after = sum;
    return *before > limit * (1.0 + 1e-3);
}

void gen_source_release(Source* s) {
    drop_play(s);
    std::free(s->steps);
    std::free(s->table);
    std::free(s->coef);
    s->steps = nullptr;
    s->table = nullptr;
    s->coef = nullptr;
    gf_source_free(&s->gf);
}

// ---- render thread ------------------------------------------------------------------------------------------------

// Free places in the retire queue.
static uint64_t retire_room(const GenCommandQueue* q) {
    return kRetireQueue - (q->retire_head.load(std::memory_order_relaxed) -
                           q->retire_tail.load(std::memory_order_acquire));
}

// Hand one block back to the command thread. False if the retire queue is full.
static bool retire_ptr(GenCommandQueue* q, void* p) {
    if (p == nullptr) return true;
    if (retire_room(q) < 1) return false;
    const uint64_t h = q->retire_head.load(std::memory_order_relaxed);
    q->retire[h & (kRetireQueue - 1)] = p;
    q->retire_head.store(h + 1, std::memory_order_release);
    return true;
}

// Hand the memory a source owns back to the command thread: its tables, and its filter's response and streams
// (gen_filter.h). False if the retire queue has no room for all of it.
static bool retire_source(GenCommandQueue* q, Source* s) {
    void* own[] = {s->steps, s->table, s->coef, s->gf.steps, s->gf.stream, s->gf.fading, s->gf.next};
    uint32_t need = 0;
    for (void* p : own) need += p != nullptr;
    if (need == 0) {
        drop_play(s);
        return true;
    }
    if (retire_room(q) < need) return false;
    drop_play(s);
    for (void* p : own) retire_ptr(q, p);
    s->steps = nullptr;
    s->table = nullptr;
    s->coef = nullptr;
    s->gf.steps = nullptr;
    s->gf.stream = s->gf.fading = s->gf.next = nullptr;
    return true;
}

static bool source_ended(const Source* s, uint64_t index) {
    // a streaming filter's free response plays on after the source's own end (gen_filter.h)
    const uint64_t tail = gf_tail_frames(&s->gf);
    if (s->stop_index != UINT64_MAX && index >= s->stop_index + s->ramp_frames + tail) return true;
    if (s->kind == SRC_SWEEP) return s->sweep.period == 0 && index >= s->start_index + s->sweep.frames + tail;
    if (s->kind == SRC_STEPPED_SINE && s->steps != nullptr &&
        index >= s->start_index + s->steps->prelude + s->steps->begin[s->steps->n]) return true;
    return false;
}

// Let a source end from `index`: a ramp-out of its ramp_frames. A sweep has no ramp of its own: it finishes the sweep
// it is in, with its fade, and does not repeat.
static void end_source(Source* s, uint64_t index) {
    if (s->kind == SRC_SWEEP) {
        if (s->sweep.period > 0 && index > s->start_index) {
            const uint64_t k = (index - s->start_index) / s->sweep.period;
            s->start_index += k * s->sweep.period;  // the sweep in progress keeps its frames
        }
        s->sweep.period = 0;
        return;
    }
    if (s->stop_index == UINT64_MAX || s->stop_index > index) s->stop_index = index;
}

static void remap(GenCommandQueue* q, int from, int to) {
    for (uint32_t t = 0; t < kMaxTones; ++t)
        if (q->source[t] == from) q->source[t] = to;
    for (int& slot : q->slot_source)
        if (slot == from) slot = to;
}

// Remove the sources that have ended before `index` (a source a tone still plays stays), moving the last source into
// the freed place; their memory goes to the retire queue. A sweep that has ended by itself frees its source number.
static void collect(GenCommandQueue* q, Generator* g, uint64_t index) {
    for (uint32_t si = 0; si < g->n_sources;) {
        Source* s = &g->src[si];
        bool keep = !source_ended(s, index);
        for (uint32_t t = 0; t < kMaxTones && !keep; ++t) keep = q->source[t] == static_cast<int>(si);
        if (keep) {
            ++si;
            continue;
        }
        if (!retire_source(q, s)) {  // no room to hand its memory back now: try at a later block
            ++si;
            continue;
        }
        for (int& slot : q->slot_source)
            if (slot == static_cast<int>(si)) slot = -1;
        const uint32_t last = g->n_sources - 1;
        if (si != last) {
            g->src[si] = g->src[last];
            remap(q, static_cast<int>(last), static_cast<int>(si));
        }
        std::memset(&g->src[last], 0, sizeof(Source));
        --g->n_sources;
    }
}

// A tone or a wave whose phase is counted from output frame 0: its phase phi at its start frame `index0` becomes
// phi + index0 * step, so that at frame n it is phi + n * step whenever it started (interfaces.md, Section 8.6).
static void count_from_origin(ToneState* t) { t->phase0 += t->index0 * t->step; }

// A new tone plays through its slot's filter from its first frame, at the response for its step (gen_filter.h); its
// ramp-in multiplies the filtered tone, so it starts in the filter's steady state.
static void tone_filter(GenCommandQueue* q, Generator* g, int n, uint32_t t) {
    gf_attach_tone(&g->src[n].gf, q->filter[t], g->src[n].tone.step, q->ramp_frames);
    g->src[n].slot = t;  // tone t is row t, for its modulation (gen_mod.h)
}

static void tone_set(GenCommandQueue* q, Generator* g, const GenCommand* c, uint64_t index) {
    const uint32_t t = c->tone;
    const int s = q->source[t];
    if (s < 0) {  // start with a ramp-in, at its phase from the origin
        int n = gen_add_tone(g, c->channel_mask, c->freq_hz, c->amplitude, c->phase_rad, index, UINT64_MAX,
                             q->ramp_frames);
        if (n < 0) return;
        count_from_origin(&g->src[n].tone);
        g->src[n].coherent = 1;
        tone_filter(q, g, n, t);
        q->source[t] = n;
    } else if (c->continuous) {
        // A knob's step (framework_plan.md, Section 154, case B2): the phase runs on through the change of frequency,
        // with no cross-fade, and the tone stays a tone counted from frame 0, at the phase p(index) - index * step'
        // there (Eq. 542), which code 77 gives (kind 4). The phase in the command is not used, and the phase last set
        // stays the one later commands are compared with, so that a change of level that sends it again keeps the
        // phase as it runs. A change of level or outputs in the same command cross-fades at the running phase.
        if (c->freq_hz != q->freq[t]) {
            if (!gen_retune_now(g, s, c->freq_hz, index)) return;
            q->freq[t] = c->freq_hz;
        }
        if (c->amplitude != q->amplitude[t] || c->channel_mask != q->mask[t]) {
            const uint64_t phase = gen_tone_phase(g, s, index);
            const double rad = static_cast<double>(phase) * (2.0 * kPiD / kTwoTo64);
            const int n = gen_add_tone(g, c->channel_mask, c->freq_hz, c->amplitude, rad, index, UINT64_MAX,
                                       q->ramp_frames);
            if (n < 0) return;  // no free source: the level stays as it was
            tone_filter(q, g, n, t);
            g->src[s].stop_index = index;
            q->source[t] = n;
            q->amplitude[t] = c->amplitude;
            q->mask[t] = c->channel_mask;
        }
        return;
    } else if (c->freq_hz != q->freq[t] || c->phase_rad != q->phase[t]) {
        // A new frequency or phase: cross-fade into the tone at its phase from the origin, so that it keeps its
        // relation to the other sources (a phase-continuous retune would lose it; the lock-in's controller retunes
        // continuously itself, through gen_retune).
        int n = gen_add_tone(g, c->channel_mask, c->freq_hz, c->amplitude, c->phase_rad, index, UINT64_MAX,
                             q->ramp_frames);
        if (n < 0) return;  // no free source: keep the old tone unchanged
        count_from_origin(&g->src[n].tone);
        g->src[n].coherent = 1;
        tone_filter(q, g, n, t);
        g->src[s].stop_index = index;
        q->source[t] = n;
    } else {
        if (c->amplitude != q->amplitude[t] || c->channel_mask != q->mask[t]) {
            // Cross-fade: the old tone ramps out from `index` while a new one, at the same frequency and phase, ramps
            // in; the two raised-cosine ramps add to one, so the amplitude moves smoothly from old to new.
            uint64_t phase = gen_tone_phase(g, s, index);
            double rad = static_cast<double>(phase) * (2.0 * kPiD / kTwoTo64);
            int n = gen_add_tone(g, c->channel_mask, c->freq_hz, c->amplitude, rad, index, UINT64_MAX,
                                 q->ramp_frames);
            if (n < 0) return;  // no free source: keep the old tone unchanged
            tone_filter(q, g, n, t);
            g->src[s].stop_index = index;
            q->source[t] = n;
        }
    }
    q->freq[t] = c->freq_hz;
    q->phase[t] = c->phase_rad;
    q->amplitude[t] = c->amplitude;
    q->mask[t] = c->channel_mask;
}

static void tone_off(GenCommandQueue* q, Generator* g, uint32_t t, uint64_t index) {
    const int s = q->source[t];
    if (s < 0) return;
    g->src[s].stop_index = index;  // ramp-out
    q->source[t] = -1;
}

// Copy a finished source into the generator, starting at `index`. Returns its number, or -1 if the generator is full.
static int insert_source(GenCommandQueue* q, Generator* g, const Source* s, uint64_t index, bool coherent) {
    if (g->n_sources >= kMaxSources) collect(q, g, index);
    if (g->n_sources >= kMaxSources) return -1;
    Source* d = &g->src[g->n_sources];
    *d = *s;
    d->start_index = index;
    if (d->kind != SRC_SWEEP) d->stop_index = UINT64_MAX;
    if (d->kind == SRC_WAVE || d->kind == SRC_TONE || (d->kind == SRC_TABLE && d->table_play != TABLE_NATIVE)) {
        d->tone.index0 = index;  // the starting phase holds at the source's first frame
        d->tone.pending = false;
        if (coherent) count_from_origin(&d->tone);  // ... or at output frame 0 (Section 8.6)
    }
    d->coherent = (coherent && !s->from_start) ? 1u : 0u;
    return static_cast<int>(g->n_sources++);
}

static bool source_set(GenCommandQueue* q, Generator* g, GenCommand* c, uint64_t index) {
    const uint32_t k = c->tone;
    // The user's sources count their phases from output frame 0; the frequency response's excitation keeps its own.
    const int n = (k <= kFraSourceSlot) ? insert_source(q, g, &c->source, index, k < kFraSourceSlot) : -1;
    if (n < 0) {  // the generator is full (or the number is wrong): the old source keeps playing
        retire_source(q, &c->source);
        q->dropped.fetch_add(1, std::memory_order_relaxed);
        return false;
    }
    if ((c->kind == GC_FRA_SET || c->kind == GC_SOURCE_SET) && c->source.stop_index != UINT64_MAX)
        g->src[n].stop_index = index + c->source.stop_index;
    c->source.steps = nullptr;  // the generator's copy owns the memory now
    c->source.play = nullptr;   // ... and counts as the view's user
    c->source.table = nullptr;
    c->source.coef = nullptr;
    c->source.gf.steps = nullptr;
    c->source.gf.stream = c->source.gf.fading = c->source.gf.next = nullptr;
    g->src[n].slot = k < kFraSourceSlot ? kGfSourceSlot0 + k : kGfFraSlot;  // its row (gen_mod.h)
    const int old = q->slot_source[k];  // read after insert_source, which may have moved sources
    if (old >= 0) end_source(&g->src[old], index);  // cross-fade: the old ramps out as the new ramps in
    q->slot_source[k] = n;
    return true;
}

// A filter slot's new filter (gen_filter.h): the slot's tone, and any tone still using the old filter, and a DC source
// move to the new response over the ramp; a streaming source cross-fades to the new stream; the old filter goes back
// to the command thread. Waves and tables are built again by the command thread and come as a replacement
// (GC_SOURCE_SET) right after this command.
static void filter_set(GenCommandQueue* q, Generator* g, GenCommand* c, uint64_t index) {
    const uint32_t f = c->tone;
    GenFilter* old = nullptr;
    if (f < kGfSlots) {
        old = q->filter[f];
        GenFilter* nf = c->filter;
        q->filter[f] = nf;
        c->filter = nullptr;
        for (uint32_t si = 0; si < g->n_sources; ++si) {
            Source* s = &g->src[si];
            if (s->kind != SRC_TONE) continue;
            const bool here = f < kMaxTones && q->source[f] == static_cast<int>(si);
            if (!here && (old == nullptr || s->gf.filter != old)) continue;
            const ToneState* t = &s->tone;
            const uint64_t step = (t->pending && index >= t->pending_index) ? t->pending_step : t->step;
            gf_set_tone_filter(&s->gf, nf, step, index, q->ramp_frames);
        }
        const int si = f >= kMaxTones ? q->slot_source[f - kMaxTones] : -1;
        if (si >= 0) {
            Source* s = &g->src[si];
            if (s->kind == SRC_DC) gf_set_dc_filter(&s->gf, nf, index, q->ramp_frames);
            if (c->stream != nullptr && gf_streaming_kind(s->kind)) {
                s->gf.ramp = q->ramp_frames;
                retire_ptr(q, gf_stream_change(&s->gf, c->stream, index));  // a change that waited and was overtaken
                c->stream = nullptr;
            }
        }
    }
    retire_ptr(q, c->filter);  // a slot out of range
    retire_ptr(q, c->stream);  // no streaming source to take it
    c->filter = nullptr;
    c->stream = nullptr;
    retire_ptr(q, old);
}

static void publish_tone(GenCommandQueue* q, Generator* g, uint32_t t, uint64_t index) {
    ToneReference* r = &q->tone_ref[t];
    const uint64_t s0 = r->seq.load(std::memory_order_relaxed);
    r->seq.store(s0 + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    const int s = q->source[t];
    if (s < 0) {
        r->playing = 0;
        r->index0 = index;  // where it stopped: the generator trigger's switch (race_audit.md, RACE-8)
    } else {
        const ToneState* ts = &g->src[s].tone;
        r->playing = 1;
        r->index0 = index;
        r->phase0 = gen_tone_phase(g, s, index);
        r->step = (ts->pending && index >= ts->pending_index) ? ts->pending_step : ts->step;
    }
    r->seq.store(s0 + 2, std::memory_order_release);
}

// Source slot k's phase reference, as publish_tone does for a tone: only a sine or waveform source keeps a phase.
static void publish_source(GenCommandQueue* q, Generator* g, uint32_t k, uint64_t index) {
    ToneReference* r = &q->source_ref[k];
    const uint64_t s0 = r->seq.load(std::memory_order_relaxed);
    r->seq.store(s0 + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    const int s = q->slot_source[k];
    if (s < 0 || (g->src[s].kind != SRC_TONE && g->src[s].kind != SRC_WAVE &&
                  !(g->src[s].kind == SRC_TABLE && g->src[s].table_play != TABLE_NATIVE))) {
        r->playing = 0;
    } else {
        const ToneState* ts = &g->src[s].tone;
        r->playing = 1;
        r->index0 = index;
        r->phase0 = gen_tone_phase(g, s, index);
        r->step = (ts->pending && index >= ts->pending_index) ? ts->pending_step : ts->step;
    }
    r->seq.store(s0 + 2, std::memory_order_release);
}

// Row r's own modulators' phase references (gen_mod.h): the phase at output frame 0 and the step, or not playing.
static void publish_mod(GenCommandQueue* q, Generator* g, uint32_t r) {
    for (uint32_t part = 0; part < 2; ++part) {
        ToneReference* ref = &q->mod_ref[r][part];
        uint64_t p0 = 0, st = 0;
        const uint32_t playing = gen_mod_reference(g, r, part, &p0, &st) ? 1u : 0u;
        if (playing == ref->playing && (!playing || (p0 == ref->phase0 && st == ref->step))) continue;
        const uint64_t s0 = ref->seq.load(std::memory_order_relaxed);
        ref->seq.store(s0 + 1, std::memory_order_relaxed);
        std::atomic_thread_fence(std::memory_order_release);
        ref->playing = playing;
        ref->index0 = 0;
        ref->phase0 = p0;
        ref->step = st;
        ref->seq.store(s0 + 2, std::memory_order_release);
    }
}

void gen_commands_apply(GenCommandQueue* q, Generator* g, uint64_t index) {
    const uint64_t first = q->tail.load(std::memory_order_relaxed);
    uint64_t tail = first;
    const uint64_t head = q->head.load(std::memory_order_acquire);
    collect(q, g, index);
    for (uint32_t si = 0; si < g->n_sources; ++si) {  // streaming filters whose cross-fade has ended (gen_filter.h)
        GfSource* f = &g->src[si].gf;
        if (f->fade_frames == 0 && f->fading != nullptr && retire_ptr(q, f->fading)) f->fading = nullptr;
        gf_stream_promote(f, index);
    }
    if (tail != head) {
        // The latest command per tone wins, so that several changes queued within one block become one change. Source
        // changes are applied in order, each with its own cross-fade.
        GenCommand latest[kMaxTones];
        bool have[kMaxTones] = {};
        for (; tail != head; ++tail) {
            GenCommand* c = &q->items[tail & (kGenQueue - 1)];
            // a filter change hands back up to three blocks: without room for them it waits for a later block, and
            // the commands after it with it, so that they keep their order
            if (c->kind == GC_FILTER_SET && retire_room(q) < 3) break;
            // A start taken by the command thread before a stop that this thread has applied since: built or queued
            // while Stop went through, it is dropped, so that nothing plays after Stop (race_audit.md, RACE-3).
            // Stops and filter changes always apply.
            if ((c->kind == GC_TONE_SET || c->kind == GC_SOURCE_SET || c->kind == GC_FRA_SET) &&
                c->stop_gen < q->stop_seen.load(std::memory_order_relaxed)) {
                if (c->kind != GC_TONE_SET) retire_source(q, &c->source);
                if (c->kind == GC_FRA_SET) {  // the FRA hears it as a refused start
                    q->fra_start.store(UINT64_MAX, std::memory_order_relaxed);
                    q->fra_ticket.store(c->ticket, std::memory_order_release);
                }
                q->dropped_by_stop.fetch_add(1, std::memory_order_relaxed);
                continue;
            }
            switch (c->kind) {
            case GC_TONE_SET:
            case GC_TONE_OFF:
                if (c->tone < kMaxTones) {
                    // a knob's step stays continuous when a later command of the same batch keeps its frequency and
                    // phase, a change of level for instance (framework_plan.md, Section 154)
                    const bool keep = have[c->tone] && latest[c->tone].continuous != 0 &&
                                      c->freq_hz == latest[c->tone].freq_hz &&
                                      c->phase_rad == latest[c->tone].phase_rad;
                    latest[c->tone].continuous = c->kind == GC_TONE_SET && (c->continuous != 0 || keep) ? 1u : 0u;
                    latest[c->tone].kind = c->kind;
                    latest[c->tone].tone = c->tone;
                    latest[c->tone].channel_mask = c->channel_mask;
                    latest[c->tone].freq_hz = c->freq_hz;
                    latest[c->tone].amplitude = c->amplitude;
                    latest[c->tone].phase_rad = c->phase_rad;
                    have[c->tone] = true;
                }
                break;
            case GC_SOURCE_SET: source_set(q, g, c, index); break;
            case GC_FRA_SET:
                q->fra_start.store(source_set(q, g, c, index) ? index : UINT64_MAX, std::memory_order_relaxed);
                q->fra_ticket.store(c->ticket, std::memory_order_release);
                break;
            case GC_FRA_STOP:
                if (q->slot_source[kFraSourceSlot] >= 0) {
                    Source& source = g->src[q->slot_source[kFraSourceSlot]];
                    if (source.start_index >= index) source.ramp_frames = 0;
                    if (source.stop_index > index) source.stop_index = index;
                    source.gf.hold = 0;  // nothing records it any more: a filter's free response fades at once
                    q->slot_source[kFraSourceSlot] = -1;
                }
                break;
            case GC_SOURCE_OFF:
                if (c->tone < kMaxSourceSlots && q->slot_source[c->tone] >= 0) {
                    end_source(&g->src[q->slot_source[c->tone]], index);
                    q->slot_source[c->tone] = -1;
                }
                break;
            case GC_SOURCE_BURST:
                if (c->tone < kMaxSourceSlots && q->slot_source[c->tone] >= 0)
                    gen_set_burst(g, q->slot_source[c->tone], c->burst_period, c->burst_on);
                break;
            case GC_FILTER_SET: filter_set(q, g, c, index); break;
            case GC_MOD_SET:
                if (c->tone < kModRows) gen_mod_set(g, c->tone, &c->mod, index);
                break;
            default: break;
            }
        }
        for (uint32_t t = 0; t < kMaxTones; ++t) {
            if (!have[t]) continue;
            if (latest[t].kind == GC_TONE_SET) tone_set(q, g, &latest[t], index);
            if (latest[t].kind == GC_TONE_OFF) tone_off(q, g, t, index);
            publish_tone(q, g, t, index);
        }
        for (uint32_t k = 0; k < kMaxSourceSlots; ++k) publish_source(q, g, k, index);
        q->applied_index.store(index, std::memory_order_release);
    }
    // the modulators' references, also when a setting that waited for a fade has started since (gen_mod.h)
    if (g->mod != nullptr)
        for (uint32_t r = 0; r < kModRows; ++r) publish_mod(q, g, r);
    uint32_t playing = 0;
    for (uint32_t k = 0; k < kMaxSourceSlots; ++k)
        if (q->slot_source[k] >= 0) playing |= 1u << k;
    q->slot_playing.store(playing, std::memory_order_relaxed);
    if (tail != first) q->tail.store(tail, std::memory_order_release);
}

void gen_commands_stop(GenCommandQueue* q, Generator* g, uint64_t index, uint64_t generation) {
    for (uint32_t i = 0; i < g->n_sources; ++i) {
        g->src[i].stop_index = index;
        g->src[i].ramp_frames = 0;
        g->src[i].gf.cut = 1;  // no free response of a streaming filter after an urgent stop
    }
    for (int& slot : q->slot_source) slot = -1;
    for (uint32_t t = 0; t < kMaxTones; ++t) {
        if (q->source[t] < 0) continue;
        q->source[t] = -1;
        publish_tone(q, g, t, index);
    }
    for (uint32_t k = 0; k < kMaxSourceSlots; ++k) publish_source(q, g, k, index);
    collect(q, g, index);
    q->slot_playing.store(0, std::memory_order_relaxed);
    q->stop_seen.store(generation, std::memory_order_release);
}

// ---- command thread -------------------------------------------------------------------------------------------------

bool gen_commands_build(Generator* st, const SourceRequest* r, uint32_t default_ramp, Source* out, double* info,
                        const char** why) {
    st->n_sources = 0;  // the staging generator holds no source between calls
    const double fs = st->sample_rate, nyq = 0.5 * fs;
    // the ramp: fade_s seconds; 0 takes the queue's ramp; a negative value means none (a ramp of 0 ms asked for)
    const uint32_t ramp = r->fade_s > 0.0 ? static_cast<uint32_t>(std::llround(r->fade_s * fs))
                          : r->fade_s < 0.0 ? 0u : default_ramp;
    const uint32_t mask = r->channel_mask;
    *info = 0.0;
    *why = "settings out of range";
// a refusal names the setting at fault, in at most 63 characters (the reply field of a command record)
#define REFUSE(text)  \
    do {              \
        *why = text;  \
        return false; \
    } while (0)
    const bool level_ok = r->amplitude >= 0.0;
    int n = -1;
    switch (r->kind) {
    case SRK_WHITE_NOISE:
        if (!level_ok) REFUSE("level must be 0 or more");
        n = gen_add_noise(st, mask, r->amplitude, r->seed, r->sub == 1, 0, UINT64_MAX, ramp);
        break;
    case SRK_PINK_NOISE:
        if (!level_ok) REFUSE("level must be 0 or more");
        n = gen_add_pink(st, mask, r->amplitude, r->seed, 0, UINT64_MAX, ramp);
        break;
    case SRK_WAVE:
        if (!(r->freq > 0.0 && r->freq < nyq)) REFUSE("frequency not in 0 to fs/2");
        if (r->sub > WAVE_SAWTOOTH) REFUSE("wave shape out of range");
        // a pulse of duty 0 or 1 has no edge to place, a triangle of symmetry 0 or 1 no slope on one side
        // (framework_plan.md, Section 126.7); refused with its reason, not as "no room for another source"
        if (!(r->duty > 0.0 && r->duty < 1.0)) REFUSE("duty not between 0 and 100 %");
        if (!level_ok) REFUSE("level must be 0 or more");
        n = gen_add_wave(st, mask, static_cast<WaveShape>(r->sub), r->freq, r->amplitude, r->duty, r->phase_rad, 0,
                         UINT64_MAX, ramp);
        break;
    case SRK_DC:
        if (!std::isfinite(r->amplitude)) REFUSE("DC value is not a number");
        n = gen_add_dc(st, mask, r->amplitude, 0, UINT64_MAX, ramp);
        break;
    case SRK_SWEEP: {
        if (!(r->freq > 0.0 && r->freq <= nyq && r->freq2 > 0.0 && r->freq2 <= nyq)) REFUSE("sweep Hz not in 0 to fs/2");
        if (!(r->length_s > 0.0)) REFUSE("sweep length must be above 0");
        if (r->sub > SWEEP_LINEAR) REFUSE("sweep kind out of range");
        if (!level_ok) REFUSE("level must be 0 or more");
        const uint64_t frames = static_cast<uint64_t>(std::llround(r->length_s * fs));
        const uint64_t fade = r->fade_s > 0.0 ? static_cast<uint64_t>(std::llround(r->fade_s * fs)) : 0;
        const uint64_t period = r->period_s > 0.0 ? static_cast<uint64_t>(std::llround(r->period_s * fs)) : 0;
        n = gen_add_sweep(st, mask, static_cast<SweepKind>(r->sub), r->freq, r->freq2, frames, r->amplitude, fade,
                          period, 0);
        if (n >= 0) *info = static_cast<double>(st->src[n].sweep.frames) / fs;
        break;
    }
    case SRK_PERIODIC_NOISE:
        if (r->period < 16 || r->period > kMaxPeriod || (r->period & (r->period - 1)) != 0)
            REFUSE("period: power of 2, 16 to 2^24");  // 31 characters, within a reply's 63
        if (!(r->freq >= 0.0 && r->freq2 > r->freq)) REFUSE("band low must be below high");
        if (!(r->freq2 <= nyq)) REFUSE("band not in 0 to fs/2");
        if (!level_ok) REFUSE("level must be 0 or more");
        if (r->sub > 2) REFUSE("spectrum: 0 white, 1 pink, 2 speech");
        if (r->sub == 2)  // IEC 60268-16's speech spectrum (framework_plan.md, Section 106.9)
            n = gen_add_sti_speech_noise(st, mask, r->period, r->freq, r->freq2, r->amplitude, r->seed, 0, UINT64_MAX,
                                         ramp);
        else
            n = gen_add_periodic_noise(st, mask, r->period, r->sub == 1, r->freq, r->freq2, r->amplitude, r->seed, 0,
                                       UINT64_MAX, ramp);
        // a band with nothing to fill refused with its reason, not as "no room for another source" (framework_plan.md,
        // Section 106.9, as the duty of Section 126.7); 31 and 58 characters, within a reply's 63
        if (n == kGenBandEmpty) REFUSE("band holds no bin of the period");
        if (n == kGenBandNoStiOctave) REFUSE("band holds no bin in the STI octaves, 89.1 Hz to 11.22 kHz");
        break;
    case SRK_MULTITONE:
        if (r->period < 16 || r->period > kMaxPeriod || (r->period & (r->period - 1)) != 0)
            REFUSE("period: power of 2, 16 to 2^24");  // 31 characters, within a reply's 63
        if (r->n_tones < 1 || r->n_tones > 4) REFUSE("1 to 4 tones");
        if (r->sub > PHASES_ZERO) REFUSE("phases out of range");
        for (uint32_t i = 0; i < r->n_tones; ++i) {
            if (!(r->tone_freq[i] > 0.0 && r->tone_freq[i] < nyq)) REFUSE("tone Hz not in 0 to fs/2");
            if (!(r->tone_amp[i] >= 0.0)) REFUSE("tone level must be 0 or more");
        }
        n = gen_add_multitone(st, mask, r->period, r->tone_freq, r->tone_amp, r->n_tones,
                              static_cast<MultitonePhases>(r->sub), r->seed, 0, UINT64_MAX, ramp, info);
        break;
    case SRK_MLS:
        if (r->order < 2 || r->order > 20) REFUSE("order must be 2 to 20");
        if (!level_ok) REFUSE("level must be 0 or more");
        n = gen_add_mls(st, mask, r->order, r->amplitude, 0, UINT64_MAX, ramp);
        break;
    case SRK_PASS:  // the input channel and the gain limit are checked by the caller, which knows them
        if (r->sub > PASS_RAW) REFUSE("ring must be 0 or 1");
        if (!(std::isfinite(r->amplitude) && r->amplitude >= 0.0)) REFUSE("gain must be 0 or more");
        n = gen_add_pass(st, mask, r->input, r->sub, r->amplitude, 0, UINT64_MAX, ramp);
        break;
    case SRK_CONTROL:  // the demodulator number is checked by the caller
        if (r->sub > CQ_CONTROLLER) REFUSE("quantity out of range");
        if (!(std::isfinite(r->amplitude) && std::isfinite(r->offset))) REFUSE("scale or offset not a number");
        n = gen_add_control(st, mask, r->sub, r->input, r->amplitude, r->offset, 0, UINT64_MAX, ramp);
        break;
    case SRK_TABLE: {
        if (r->sub > 2) REFUSE("table play mode out of range");
        if (r->table_data == nullptr || r->table_len < 2 || r->table_len > kMaxArbTable)
            REFUSE("no table loaded");
        if (!level_ok) REFUSE("level must be 0 or more");
        if (r->sub == 0) {
            if (r->table_len < 3) REFUSE("cycle table: at least 3 samples");
            if (!(r->freq > 0.0 && r->freq < nyq)) REFUSE("frequency not in 0 to fs/2");
            n = gen_add_table(st, mask, r->table_data, r->table_len, TABLE_HARMONIC, r->freq, r->amplitude, 0,
                              UINT64_MAX, ramp, r->phase_rad);
        } else if (r->sub == 1) {
            n = gen_add_table(st, mask, r->table_data, r->table_len, TABLE_NATIVE, 0.0, r->amplitude, 0, UINT64_MAX,
                              ramp);
            if (n >= 0) st->src[n].from_start = 1;
        } else {
            const uint32_t eff_ramp = ramp < r->table_len / 2 ? ramp : r->table_len / 2;
            const uint64_t stop = static_cast<uint64_t>(r->table_len - eff_ramp);
            n = gen_add_table(st, mask, r->table_data, r->table_len, TABLE_NATIVE, 0.0, r->amplitude, 0, stop,
                              eff_ramp);
            if (n >= 0) st->src[n].from_start = 1;
        }
        if (n >= 0) *info = static_cast<double>(r->table_len) / fs;
        break;
    }
    case SRK_STREAM: {
        if (r->play == nullptr) REFUSE("no stream opened");
        if (!level_ok) REFUSE("gain must be 0 or more");
        n = gen_add_stream(st, r->play, mask, r->amplitude, 0, UINT64_MAX, ramp);
        break;
    }
    default:
        *why = "unknown source kind";
        return false;
    }
    if (n < 0) REFUSE("no room for another source");
#undef REFUSE
    *out = st->src[n];
    std::memset(&st->src[n], 0, sizeof(Source));  // the memory belongs to *out now
    st->n_sources = 0;
    *why = "";
    return true;
}

uint32_t gen_commands_reclaim(GenCommandQueue* q) {
    uint64_t t = q->retire_tail.load(std::memory_order_relaxed);
    const uint64_t h = q->retire_head.load(std::memory_order_acquire);
    uint32_t n = 0;
    for (; t != h; ++t, ++n) {
        std::free(q->retire[t & (kRetireQueue - 1)]);
        q->retire[t & (kRetireQueue - 1)] = nullptr;
    }
    q->retire_tail.store(t, std::memory_order_release);
    return n;
}

bool gen_commands_tone_reference(GenCommandQueue* q, uint32_t t, uint64_t* index0, uint64_t* phase0, uint64_t* step,
                                 bool* busy) {
    if (busy != nullptr) *busy = false;
    if (t >= kMaxTones) return false;
    ToneReference* r = &q->tone_ref[t];
    for (int tries = 0; tries < 1000; ++tries) {
        const uint64_t s1 = r->seq.load(std::memory_order_acquire);
        if (s1 & 1) continue;
        const uint32_t playing = r->playing;
        const uint64_t a = r->index0, b = r->phase0, c = r->step;
        std::atomic_thread_fence(std::memory_order_acquire);
        if (r->seq.load(std::memory_order_relaxed) != s1) continue;
        *index0 = a;  // a silent tone's: the output index of its stop (RACE-8)
        if (!playing) return false;
        *phase0 = b;
        *step = c;
        return true;
    }
    if (busy != nullptr) *busy = true;
    return false;
}

bool gen_commands_source_reference(GenCommandQueue* q, uint32_t k, uint64_t* index0, uint64_t* phase0, uint64_t* step) {
    if (k >= kMaxSourceSlots) return false;
    ToneReference* r = &q->source_ref[k];
    for (int tries = 0; tries < 1000; ++tries) {
        const uint64_t s1 = r->seq.load(std::memory_order_acquire);
        if (s1 & 1) continue;
        const uint32_t playing = r->playing;
        const uint64_t a = r->index0, b = r->phase0, c = r->step;
        std::atomic_thread_fence(std::memory_order_acquire);
        if (r->seq.load(std::memory_order_relaxed) != s1) continue;
        if (!playing) return false;
        *index0 = a;
        *phase0 = b;
        *step = c;
        return true;
    }
    return false;
}

bool gen_commands_mod_reference(GenCommandQueue* q, uint32_t r, uint32_t part, uint64_t* phase0, uint64_t* step) {
    if (r >= kModRows || part > 1) return false;
    ToneReference* ref = &q->mod_ref[r][part];
    for (int attempt = 0; attempt < 1000; ++attempt) {
        const uint64_t s0 = ref->seq.load(std::memory_order_acquire);
        if (s0 & 1u) continue;
        const uint32_t playing = ref->playing;
        const uint64_t p0 = ref->phase0, st = ref->step;
        std::atomic_thread_fence(std::memory_order_acquire);
        if (ref->seq.load(std::memory_order_relaxed) != s0) continue;
        if (!playing) return false;
        *phase0 = p0;
        *step = st;
        return true;
    }
    return false;
}

void gen_commands_free(GenCommandQueue* q) {
    gen_commands_reclaim(q);
    uint64_t tail = q->tail.load(std::memory_order_relaxed);
    const uint64_t head = q->head.load(std::memory_order_acquire);
    for (; tail != head; ++tail) {
        GenCommand* c = &q->items[tail & (kGenQueue - 1)];
        if (c->kind == GC_SOURCE_SET || c->kind == GC_FRA_SET) gen_source_release(&c->source);
        if (c->kind == GC_FILTER_SET) {
            std::free(c->filter);
            std::free(c->stream);
            c->filter = nullptr;
            c->stream = nullptr;
        }
    }
    q->tail.store(tail, std::memory_order_relaxed);
    for (GenFilter*& f : q->filter) {  // the slots' filters go with the queue (a new output stream removes them)
        std::free(f);
        f = nullptr;
    }
}
