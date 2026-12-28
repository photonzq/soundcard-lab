#include "live.h"

#include "db_levels.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

// the triggered average's helpers, defined with its functions below (plan Section 52)
static void savg_restart(Live* L);
static void every_trace_as_needed(Live* L);

bool live_init(Live* L, StreamViews* in, void* results, uint32_t scope_slot, uint32_t spectrum_slot,
               uint64_t max_trace_frames, uint32_t max_nfft) {
    std::memset(L, 0, sizeof(*L));
    L->in = in;
    L->channels = in->ring.channels;
    L->fs = in->hdr->sample_rate;
    L->res = results;
    L->scope_slot = scope_slot;
    L->spectrum_slot = spectrum_slot;
    L->last_break = UINT64_MAX;
    L->max_trace_frames = max_trace_frames;
    L->max_nfft = max_nfft;
    const ResultsHeader* h = static_cast<const ResultsHeader*>(results);
    if (scope_slot >= h->slot_count || spectrum_slot >= h->slot_count ||
        h->slots[scope_slot].max_channels < L->channels || h->slots[spectrum_slot].max_channels < L->channels ||
        h->slots[spectrum_slot].max_points < max_nfft / 2 + 1)
        return false;
    // The reader's buffer holds what a poll can bring: the whole ring at most.
    if (!reader_init(&L->reader, in, in->ring.capacity)) return false;
    L->trace = static_cast<float*>(
        std::malloc(static_cast<size_t>(max_trace_frames + 2 * kScopeMargin) * L->channels * sizeof(float)));
    L->trig_spec_buf = static_cast<float*>(std::malloc(static_cast<size_t>(max_nfft) * L->channels * sizeof(float)));
    L->bins = static_cast<double*>(std::malloc((max_nfft / 2 + 1) * sizeof(double)));
    L->cross = static_cast<double*>(std::malloc(2 * (max_nfft / 2 + 1) * sizeof(double)));
    return L->trace && L->trig_spec_buf && L->bins && L->cross;
}

bool live_set_raw(Live* L, StreamViews* raw) {
    if (raw == nullptr || raw == L->in) return true;
    if (raw->ring.channels != L->channels) return false;
    if (!reader_init(&L->raw_reader, raw, raw->ring.capacity)) return false;
    L->raw = raw;
    L->raw_separate = true;
    return true;
}

bool live_lockin_init(Live* L, uint32_t lockin_slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (lockin_slot >= h->slot_count || h->slots[lockin_slot].kind != RES_LOCKIN ||
        h->slots[lockin_slot].max_channels < kLockinRows || h->slots[lockin_slot].max_points < 2 * kLockinColumns)
        return false;
    lockin_init(&L->lockin, L->fs, L->channels);
    L->lockin_slot = lockin_slot;
    // A poll brings at most the reader's buffer of frames and the bank gives at most one output per frame; the 16
    // spare entries are a design choice.
    L->lockin_out_cap = static_cast<uint32_t>(L->reader.buf_frames) + 16;  // at most one output per frame
    L->lockin_out = static_cast<LockinOutput*>(std::malloc(L->lockin_out_cap * sizeof(LockinOutput)));
    L->lockin_frames = static_cast<float*>(std::malloc(static_cast<size_t>(kLockinWriteChunk) * kLockinChannels *
                                                       sizeof(float)));
    L->lockin_on = L->lockin_out != nullptr && L->lockin_frames != nullptr;
    L->lockin_break_pending = true;
    return L->lockin_on;
}

void live_lockin_stream(Live* L, StreamViews* stream, const char* name, uint32_t generation) {
    L->lockin_stream = stream;
    std::snprintf(L->lockin_name, sizeof(L->lockin_name), "%s", name ? name : "");
    L->lockin_generation = generation;
    L->lockin_break_pending = true;
}

void live_free(Live* L) {
    zoom_destroy(L->zoom, &L->lockin, false);  // its worker first: it reads the ring the bank's tap feeds
    L->zoom = nullptr;
    corr_destroy(L->corr);
    L->corr = nullptr;
    if (L->lockin_on) lockin_free(&L->lockin);
    std::free(L->lockin_out);
    std::free(L->lockin_frames);
    reader_free(&L->reader);
    if (L->raw_separate) reader_free(&L->raw_reader);
    L->raw_separate = false;
    std::free(L->trace);
    std::free(L->trig_spec_buf);
    std::free(L->bins);
    std::free(L->cross);
    if (L->welch_ready) welch_free(&L->welch);
    persist_free(&L->persist);
    persist_free(&L->xy);
    if (L->savg_ready) scope_average_free(&L->savg);
    std::free(L->savg_rec);
    std::free(L->savg_out);
    std::memset(L, 0, sizeof(*L));
}

bool live_set_scope(Live* L, const LiveScopeSettings* s) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (s->scope.span < 2 || s->scope.span > L->max_trace_frames || s->max_points < 2 ||
        s->max_points > h->slots[L->scope_slot].max_points || s->scope.trigger.channel >= L->channels)
        return false;
    // The persistence picture's columns are the span from the trace's start: another span or trigger position makes
    // its traces incomparable with the counted ones, so the picture starts again (other settings keep it, also after
    // the scope was switched off, so that the single traces taken after a Stop build up; plan Section 81.4).
    const uint64_t pre = s->scope.pre_frames < s->scope.span ? s->scope.pre_frames : s->scope.span;
    const bool same_axis = L->scope.cfg.span == s->scope.span && L->scope.cfg.pre_frames == pre;
    // the average starts again when what decides its records changes: the trigger, the mode, the span or the
    // position (a new pixel count leaves it, plan Section 52)
    const bool same_records = L->scope_on && std::memcmp(&L->scope_set.scope, &s->scope, sizeof(s->scope)) == 0;
    L->scope_set = *s;
    scope_init(&L->scope, &s->scope);
    L->scope_on = true;
    if (L->savg_ready && scope_average_on(&L->savg) && !same_records) {
        scope_average_set(&L->savg, L->savg.mode, L->savg.count, s->scope.span + 2 * kScopeMargin,
                          pre + kScopeMargin);
        savg_restart(L);
    }
    every_trace_as_needed(L);  // every trace for the persistence or the average, else one trigger at a time
    if (L->persist_on && !same_axis) {
        persist_clear(&L->persist);
        L->persist_due = true;
    }
    return true;
}

bool live_persist_init(Live* L, uint32_t persist_slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    const uint32_t ch = L->channels < kPersistMaxChannels ? L->channels : kPersistMaxChannels;
    if (persist_slot >= h->slot_count || h->slots[persist_slot].kind != RES_PERSIST ||
        h->slots[persist_slot].max_channels < ch ||
        h->slots[persist_slot].max_points < kPersistMaxWidth * kPersistMaxHeight / 4)
        return false;
    L->persist_slot = persist_slot;
    L->persist_ready = true;
    return true;
}

bool live_set_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag) {
    if (!L->persist_ready) return false;
    if (!(cfg->flags & PERSIST_ON)) {
        const uint32_t generation = L->persist.generation;
        // the largest buffers: 1600 x 800 pixels x 8 channels x 8-byte doubles = 81.9 MB (persistence.h)
        persist_free(&L->persist);  // the buffers (up to 80 MB) go when the persistence is off
        L->persist.generation = generation + 1;
        L->persist_on = false;
        every_trace_as_needed(L);  // one trigger at a time again, unless the average wants every trace
        L->persist_tag = tag;
        return true;
    }
    // Pictures per second of capture, 0.5 to 100: the range of code 39 (interfaces.md, Section 24.3), a design choice;
    // the gateway asks for 10 by default (Section 24.5, --persist-rate).
    if (!(rate_hz >= 0.5 && rate_hz <= 100.0)) return false;
    if (!persist_set(&L->persist, cfg, L->channels)) return false;
    L->persist_on = true;
    every_trace_as_needed(L);  // every trigger whose trace does not overlap the one before
    L->persist_every = static_cast<uint64_t>(L->fs / rate_hz);
    if (L->persist_every == 0) L->persist_every = 1;
    L->persist_due = true;
    L->persist_dirty = false;
    L->persist_last_fade = 1.0;
    L->persist_tag = tag;
    L->persist_lost = 0;
    return true;
}

bool live_xy_persist_init(Live* L, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (slot >= h->slot_count || h->slots[slot].kind != RES_XY_PERSIST || h->slots[slot].max_channels < 1 ||
        h->slots[slot].max_points < kPersistMaxWidth * kPersistMaxHeight / 4)
        return false;
    L->xy_slot = slot;
    L->xy_ready = true;
    return true;
}

bool live_set_xy_persist(Live* L, const PersistConfig* cfg, double rate_hz, double tag) {
    if (!L->xy_ready) return false;
    if (!(cfg->flags & PERSIST_ON)) {
        const uint32_t generation = L->xy.generation;
        // the largest buffer: 1600 x 800 pixels x 8-byte doubles = 10.24 MB (persistence.h)
        persist_free(&L->xy);  // the buffer (up to 10 MB) goes when the picture is off
        L->xy.generation = generation + 1;
        L->xy_on = false;
        L->xy_tag = tag;
        return true;
    }
    // the persistence's range of pictures per second (live_set_persist above)
    if (!(rate_hz >= 0.5 && rate_hz <= 100.0) || !(cfg->flags & PERSIST_XY)) return false;
    PersistConfig c = *cfg;
    c.flags |= PERSIST_PER_SAMPLE | PERSIST_SECONDS;  // the X-Y picture counts each interval, its length in seconds
    c.rate = L->fs;  // the stream's rate, for the frames of the last length seconds (persist_xy_held)
    if (!persist_set(&L->xy, &c, L->channels)) return false;
    L->xy_on = true;
    L->xy_every = static_cast<uint64_t>(L->fs / rate_hz);
    if (L->xy_every == 0) L->xy_every = 1;
    L->xy_due = true;
    L->xy_dirty = false;
    L->xy_tag = tag;
    return true;
}

bool live_savg_init(Live* L, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (slot >= h->slot_count || h->slots[slot].kind != RES_SCOPE_AVG || h->slots[slot].max_channels < L->channels ||
        h->slots[slot].max_points < L->max_trace_frames)
        return false;
    // the average's records hold kScopeMargin frames beyond each end of the span (live_set_scope), for the page's
    // reconstruction near its ends; slot 9 gets the span alone
    const uint64_t most = L->max_trace_frames + 2 * kScopeMargin;
    if (!scope_average_init(&L->savg, L->channels, most)) return false;
    const size_t rec = static_cast<size_t>(most + 2 * kAvgHalf) * L->channels;
    L->savg_rec = static_cast<float*>(std::malloc(rec * sizeof(float)));
    L->savg_out = static_cast<float*>(std::malloc(static_cast<size_t>(most) * L->channels * sizeof(float)));
    if (L->savg_rec == nullptr || L->savg_out == nullptr) {
        scope_average_free(&L->savg);
        return false;
    }
    L->savg_slot = slot;
    L->savg_ready = true;
    return true;
}

// Every trigger whose trace does not overlap the one before, for the persistence and for the average; else one
// trigger at a time.
static void every_trace_as_needed(Live* L) {
    scope_every_trace(&L->scope, L->persist_on || (L->savg_ready && scope_average_on(&L->savg)));
}

static void savg_restart(Live* L) {
    scope_average_clear(&L->savg);
    L->savg_q_count = 0;
    L->savg_dirty = false;
    L->savg_force = true;
}

bool live_scope_average(Live* L, ScopeAverageMode mode, uint32_t count) {
    if (!L->savg_ready) return false;
    const uint64_t span = L->scope_on ? L->scope.cfg.span : 2;
    const uint64_t pre = L->scope_on ? L->scope.cfg.pre_frames : 0;
    if (!scope_average_set(&L->savg, mode, count, (span < 2 ? 2 : span) + 2 * kScopeMargin, pre + kScopeMargin))
        return false;
    savg_restart(L);
    every_trace_as_needed(L);
    return true;
}

void live_scope_average_hold(Live* L, bool held) {
    if (!L->savg_ready) return;
    L->savg.held = held;
    L->savg_force = true;
}

void live_scope_average_restart(Live* L) {
    if (!L->savg_ready) return;
    L->savg.held = false;
    savg_restart(L);
}

void live_scope_arm(Live* L) { scope_arm(&L->scope); }
void live_scope_off(Live* L) { L->scope_on = false; }

void live_scope_follow_generator(Live* L, const TriggerConfig* trig) {
    TriggerConfig* held[] = {&L->scope_set.scope.trigger, &L->scope.cfg.trigger, &L->scope.det.cfg};
    for (TriggerConfig* c : held) {
        c->ref_index0 = trig->ref_index0;
        c->ref_phase0 = trig->ref_phase0;
        c->ref_step = trig->ref_step;
        c->ref_delta = trig->ref_delta;
        c->prev_index0 = trig->prev_index0;  // and the grid before the change, up to its switch (RACE-8)
        c->prev_phase0 = trig->prev_phase0;
        c->prev_step = trig->prev_step;
        c->prev_delta = trig->prev_delta;
        c->switch_index = trig->switch_index;
    }
    if (L->scope_on && L->savg_ready && scope_average_on(&L->savg)) savg_restart(L);
}

bool live_set_spectrum(Live* L, const WelchConfig* cfg, SpectrumScaling scaling, uint64_t min_publish_frames,
                       bool triggered) {
    if (cfg->nfft < 16 || cfg->nfft > L->max_nfft || cfg->hop == 0 || cfg->hop > cfg->nfft) return false;
    WelchConfig c = *cfg;
    c.channels = L->channels;
    if (!triggered) c.vector = false;  // a vector average needs the frames aligned to triggers (plan Section 52)
    c.sample_rate = L->fs;
    if (L->welch_ready) welch_free(&L->welch);
    L->welch_ready = welch_init(&L->welch, &c);
    if (!L->welch_ready) return false;
    L->scaling = scaling;
    L->min_publish_frames = min_publish_frames;
    L->spectrum_triggered = triggered;
    L->trig_spec_pending = false;
    L->published_segments = 0;
    L->last_spectrum_end = 0;  // a restarted average publishes even over the same frames
    L->spectrum_on = true;
    return true;
}

void live_spectrum_clear(Live* L) {
    if (L->welch_ready) {
        welch_clear(&L->welch);
        welch_hold(&L->welch, false);
    }
    L->trig_spec_pending = false;
    L->published_segments = 0;
    L->last_spectrum_end = 0;
}

void live_spectrum_off(Live* L) { L->spectrum_on = false; }

bool live_spectrum_cross(Live* L, CrossForm form, uint32_t a, uint32_t b, bool invert) {
    if (!L->welch_ready) return false;
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (form != CROSS_OFF && h->slots[L->spectrum_slot].max_channels < L->channels + 1) return false;
    if (!welch_set_cross(&L->welch, form, a, b, invert)) return false;
    L->published_segments = 0;
    L->last_spectrum_end = 0;
    return true;
}

static void publish_spectrum(Live* L);

void live_spectrum_hold(Live* L, bool held) {
    if (!L->welch_ready) return;
    welch_hold(&L->welch, held);
    if (held && L->welch.segments > 0) publish_spectrum(L);  // the held average, flagged, stays published
}

// The average's state as the scope's results carry it at byte 152 (ScopeResultInfo; plan Section 52).
static ScopeResultInfo savg_info(const Live* L) {
    ScopeResultInfo info = {};
    if (!L->savg_ready) return info;
    const ScopeAverage* a = &L->savg;
    info.records = a->records;
    info.skipped = a->skipped;
    info.generation = a->generation;
    info.mode = a->mode;
    info.count = a->count;
    info.held = a->held ? 1u : 0u;
    info.complete = scope_average_complete(a) ? 1u : 0u;
    return info;
}

// Publish interleaved frames tr (a trace from the ring, or the average) in the scope's slot, reduced to min-max pairs
// beyond max_points. tr holds `total` frames from index first_of_tr, x0_of_tr the time of its first from the trigger,
// of which `margin` at each end lie beyond the span: sent as samples, the span goes with them when the slot has room
// (RESF_MARGIN; framework_plan.md, Section 155.11), as pairs without them. The result's first_index, end_index and x0
// are the span's; the trigger time is the trace's, or the average's newest record's.
static void publish_scope_values(Live* L, const float* tr, uint64_t total, uint64_t margin, uint64_t first_of_tr,
                                 double trigger_time, double x0_of_tr, bool triggered, uint32_t extra_flags) {
    const uint32_t ch = L->channels;
    ResultBuffer* b = results_begin(L->res, L->scope_slot);
    float* v = results_values(b);
    const uint32_t maxp = L->scope_set.max_points;
    const uint64_t cap = static_cast<const ResultsHeader*>(L->res)->slots[L->scope_slot].max_points;
    if (2 * margin >= total) margin = 0;
    const uint64_t frames = total - 2 * margin;  // the span's own
    const uint64_t first_index = first_of_tr + margin;
    const double x0 = x0_of_tr + static_cast<double>(margin) / L->fs;
    const float* span = tr + margin * ch;
    uint32_t points, flags = 0;
    double dx;
    if (frames <= maxp) {
        const bool wide = margin > 0 && total <= cap;
        const float* src = wide ? tr : span;
        const uint64_t n = wide ? total : frames;
        points = static_cast<uint32_t>(n);
        for (uint32_t k = 0; k < ch; ++k)
            for (uint64_t i = 0; i < n; ++i) v[k * points + i] = src[i * ch + k];
        dx = 1.0 / L->fs;
        if (wide) flags |= RESF_MARGIN;
    } else {
        // Minimum-maximum pairs: pair j covers frames [j * frames / pairs, (j + 1) * frames / pairs).
        // The peak detect reduction (live.h): the integer boundaries split the frames into `pairs` runs whose lengths
        // differ by at most one, every frame in exactly one run, so no extreme is lost; since frames > maxp >= 2 pairs
        // here, every run holds at least two frames and the guard e <= a never acts. dx is the mean run, frames / pairs
        // frames, in seconds.
        const uint32_t pairs = maxp / 2;
        points = 2 * pairs;
        for (uint32_t k = 0; k < ch; ++k) {
            for (uint32_t j = 0; j < pairs; ++j) {
                uint64_t a = j * frames / pairs, e = (j + 1) * frames / pairs;
                if (e <= a) e = a + 1;
                float lo = span[a * ch + k], hi = lo;
                for (uint64_t i = a + 1; i < e; ++i) {
                    float x = span[i * ch + k];
                    lo = x < lo ? x : lo;
                    hi = x > hi ? x : hi;
                }
                v[k * points + 2 * j] = lo;
                v[k * points + 2 * j + 1] = hi;
            }
        }
        dx = static_cast<double>(frames) / pairs / L->fs;
        flags |= RESF_MINMAX;
    }
    if (triggered) flags |= RESF_TRIGGERED;
    if (L->filtered_active) flags |= RESF_FILTERED;
    if (L->scope.stopped) flags |= RESF_STOPPED;
    if (!(extra_flags & RESF_AVERAGED) && L->last_break != UINT64_MAX && L->last_break > first_index &&
        L->last_break < first_index + frames)
        flags |= RESF_BREAK;
    flags |= extra_flags;
    b->kind = RES_SCOPE;
    b->channels = ch;
    b->points = points;
    b->flags = flags;
    b->first_index = first_index;
    b->end_index = first_index + frames;
    b->trigger_time = trigger_time;
    b->x0 = x0;
    b->dx = dx;
    b->sample_rate = L->fs;
    b->trigger_channel = L->scope_set.scope.trigger.channel;
    b->trace_frames = frames;
    const ScopeResultInfo info = savg_info(L);
    std::memcpy(b->pad, &info, sizeof(info));  // the scope's own info at byte 152 (plan Section 52)
    results_publish(L->res, L->scope_slot, b);
}

// A trace sent as samples goes with kScopeMargin frames beyond each end (RESF_MARGIN), the caller having waited for
// those after its end, unless a break lies among them or the first were overwritten: then the span alone.
static void publish_scope(Live* L, const ScopeTrace* t) {
    const uint64_t K = L->in->hdr->largest_write_frames;
    uint64_t m = 0;
    if (t->frames <= L->scope_set.max_points && t->first_index >= kScopeMargin) {
        const uint64_t a = t->first_index - kScopeMargin, e = t->first_index + t->frames + kScopeMargin;
        if (!(L->last_break != UINT64_MAX && L->last_break > a && L->last_break < e)) m = kScopeMargin;
    }
    LossyCopy c = ring_copy_lossy(&L->in->ring, t->first_index - m, t->frames + 2 * m, K, L->trace);
    if (m > 0 && (c.frames != t->frames + 2 * m || c.first_index != t->first_index - m)) {
        m = 0;
        c = ring_copy_lossy(&L->in->ring, t->first_index, t->frames, K, L->trace);
    }
    if (c.frames == 0 || c.first_index != t->first_index - m) {
        // The trace's start was overwritten before it could be copied; in Single mode re-arm so the scope never stays
        // silently stopped without publishing a trace.
        if (L->scope.cfg.mode == TRIG_SINGLE && L->scope.stopped) scope_arm(&L->scope);
        return;
    }
    publish_scope_values(L, L->trace, c.frames, m, t->first_index - m, t->trigger_time,
                         (static_cast<double>(t->first_index - m) - t->trigger_time) / L->fs, t->triggered, 0);
}

// The average: the reduced trace in the scope's slot, and, when `full`, the full-rate rows in slot 9.
static void publish_average(Live* L, bool full) {
    const ScopeAverage* a = &L->savg;
    scope_average_frames(a, L->savg_out);
    const double t0 = L->savg_last_trigger - static_cast<double>(a->pre);
    const uint64_t first = t0 > 0.0 ? static_cast<uint64_t>(std::floor(t0)) : 0;
    const double x0 = -static_cast<double>(a->pre) / L->fs;
    // the average's records reach kScopeMargin frames beyond each end of the span (live_set_scope)
    const uint64_t m = a->span > 2 * kScopeMargin + 1 ? kScopeMargin : 0;
    publish_scope_values(L, L->savg_out, a->span, m, first, L->savg_last_trigger, x0, true, RESF_AVERAGED);
    if (!full) return;
    // slot 9: the span alone, as the readout and the trace CSVs read it
    const uint64_t span = a->span - 2 * m;
    ResultBuffer* b = results_begin(L->res, L->savg_slot);
    float* v = results_values(b);
    const uint32_t ch = L->channels;
    for (uint32_t c = 0; c < ch; ++c)
        for (uint64_t i = 0; i < span; ++i) v[c * span + i] = L->savg_out[(i + m) * ch + c];
    b->kind = RES_SCOPE_AVG;
    b->channels = ch;
    b->points = static_cast<uint32_t>(span);
    b->flags = RESF_AVERAGED | RESF_TRIGGERED | (L->filtered_active ? static_cast<uint32_t>(RESF_FILTERED) : 0u);
    b->first_index = first + m;
    b->end_index = first + m + span;
    b->trigger_time = L->savg_last_trigger;
    b->x0 = x0 + static_cast<double>(m) / L->fs;
    b->dx = 1.0 / L->fs;
    b->sample_rate = L->fs;
    b->trigger_channel = L->scope_set.scope.trigger.channel;
    b->trace_frames = span;
    const ScopeResultInfo info = savg_info(L);
    std::memcpy(b->pad, &info, sizeof(info));
    results_publish(L->res, L->savg_slot, b);
}

static void publish_spectrum(Live* L) {
    Welch* w = &L->welch;
    const uint32_t ch = L->channels, bins = welch_bins(w);
    ResultBuffer* b = results_begin(L->res, L->spectrum_slot);
    float* v = results_values(b);
    for (uint32_t k = 0; k < ch; ++k) {
        if (L->scaling == SCALE_DENSITY_DB) welch_density(w, k, L->bins);
        else welch_power(w, k, L->bins);
        // The power scaling writes 10 log10(2 P), P being the one-sided power of the bin in FS^2 (spectrum.h: a sine of
        // amplitude A centred on a bin gives P = A^2 / 2), so that the sine reads 20 log10 A and a full-scale sine
        // 0 dBFS; the density scaling writes 10 log10 S in dB re FS^2/Hz (interfaces.md, Section 10, "Values"). A bin
        // with no power reads -300 dB; the threshold 1e-30 is the power whose 10 log10 is exactly -300, so the
        // mapping is continuous there. db_levels takes the logarithm of the row at once through the compiler's vector
        // log10, floored in place in L->bins (db_levels.h; performance_review.md, "The dB conversion timed"); a NaN
        // reads -300 dB, as it did.
        db_levels(L->bins, L->scaling == SCALE_DENSITY_DB ? 1.0 : 2.0, bins, v + static_cast<size_t>(k) * bins,
                  L->bins);
    }
    uint32_t rows = ch, flags = welch_complete(w) ? RESF_COMPLETE : 0u;
    if (w->held) flags |= RESF_HELD;
    if (L->filtered_active) flags |= RESF_FILTERED;
    if (w->cross_form != CROSS_OFF) {
        // The cross row: |G_ab| or max(Re G_ab, 0+) in dB, in the same scaling as the channels' rows; or Re G_ab with
        // its sign (CROSS_REAL_SIGNED) as the linear value whose 10 log10 the dB forms would write (FS^2, or FS^2/Hz).
        const bool density = L->scaling == SCALE_DENSITY_DB;
        const bool linear = w->cross_form == CROSS_REAL_SIGNED;
        welch_cross(w, density, L->cross);
        for (uint32_t i = 0; i < bins; ++i) {
            const double re = L->cross[2 * i], im = L->cross[2 * i + 1];
            double g = w->cross_form == CROSS_MAGNITUDE ? std::sqrt(re * re + im * im) : re;
            if (!density) g *= 2.0;
            v[ch * bins + i] = static_cast<float>(linear ? g : g > 1e-30 ? 10.0 * std::log10(g) : -300.0);
        }
        rows = ch + 1;
        flags |= RESF_CROSS;
    }
    if ((flags & RESF_CROSS) && w->cross_invert) flags |= RESF_CROSS_INVERTED;  // plan Section 85.6
    b->kind = RES_SPECTRUM;
    b->channels = rows;
    b->points = bins;
    b->flags = flags;
    b->cross_form = w->cross_form;
    b->cross_a = w->cross_a;
    b->cross_b = w->cross_b;
    b->hop = w->cfg.hop;
    b->equivalent_segments = welch_equivalent_segments(w);
    SpectrumResultInfo sinfo = {};
    sinfo.rejected_segments = w->rejected;
    std::memcpy(b->pad, &sinfo, sizeof(sinfo));  // the spectrum's own info at byte 152 (Section 51)
    b->first_index = w->acc_first_index;
    b->end_index = w->acc_end_index;
    b->trigger_time = 0.0;
    b->x0 = 0.0;
    b->dx = welch_bin_hz(w);
    b->sample_rate = L->fs;
    b->segments = w->segments;
    b->window = w->cfg.window;
    b->average = w->cfg.average;
    b->average_count = w->cfg.average_count;
    b->scaling = L->scaling;
    b->enbw_bins = welch_enbw_bins(w);
    b->nfft = w->cfg.nfft;
    results_publish(L->res, L->spectrum_slot, b);
    L->published_segments = w->segments;
    L->last_spectrum_end = w->acc_end_index;
}

void live_lockin_snapshot(Live* L) {
    if (!L->lockin_on) return;
    LockinBank* k = &L->lockin;
    ResultBuffer* b = results_begin(L->res, L->lockin_slot);
    double* v = reinterpret_cast<double*>(results_values(b));
    std::memset(v, 0, sizeof(double) * kLockinRows * kLockinColumns);
    const double rate = lockin_rate(k);
    uint64_t latest = 0;
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        const Demodulator* d = &k->d[j];
        double* r = v + j * kLockinColumns;
        if (!d->enabled) continue;
        double mx, my, sx, sy;
        lockin_stats(k, j, &mx, &my, &sx, &sy);
        const double enbw = d->enbw;  // the filter's with the bank's means (interfaces.md, Section 16.7)
        double X = d->X, Y = d->Y;
        if (d->cfg.ratio_to >= 0 && d->hcount > 0) {  // the ratio as published: the latest history entry
            const uint32_t q = (d->hpos + d->nw - 1) % d->nw;
            X = d->hist[2 * q];
            Y = d->hist[2 * q + 1];
        }
        // r[0] holds flags as the sum of bit values: 1 enabled, 2 settled, 4 overload, 8 reference missing
        // (interfaces.md, Section 16.3); the other columns are the values named.
        r[0] = 1.0 + (lockin_settled(k, j) ? 2.0 : 0.0) + (d->overload ? 4.0 : 0.0) + (d->ref_missing ? 8.0 : 0.0);
        r[1] = X;
        r[2] = Y;
        r[3] = std::sqrt(X * X + Y * Y);
        r[4] = std::atan2(Y, X);
        r[5] = mx;
        r[6] = my;
        r[7] = sx;
        r[8] = sy;
        r[9] = d->ref_hz;
        r[10] = d->cfg.poles ? d->cfg.tau : static_cast<double>(d->L) / k->fs;
        r[11] = d->cfg.poles;
        r[12] = enbw;
        r[13] = rate;
        r[14] = static_cast<double>(d->out_index);
        r[15] = L->lockin_generation;
        if (d->out_index > latest) latest = d->out_index;
    }
    for (uint32_t p = 0; p < kMaxPlls; ++p) {
        double* r = v + (kMaxDemods + p) * kLockinColumns;
        if (!k->pll_on[p]) continue;
        const Pll* q = &k->pll[p];
        r[0] = 1.0 + (q->locked ? 2.0 : 0.0);
        r[1] = pll_frequency(q);
        r[2] = pll_phase_error_rms(q);
        r[3] = q->amplitude;
        r[4] = q->cfg.bandwidth;
        r[5] = q->cfg.channel;
        r[6] = 1.0;
        r[7] = q->locked ? static_cast<double>(k->next_index - q->locked_since) / k->fs : 0.0;
        r[14] = static_cast<double>(k->next_index);
    }
    // the fast demodulators (feedback.h): settings from the command thread's own copy, values from the newest output
    for (uint32_t j = 0; L->fast != nullptr && j < kFastDemods; ++j) {
        double* r = v + (kMaxDemods + kMaxPlls + j) * kLockinColumns;
        const FastConfig& c = L->fast->pending.cfg[j];
        FastOut o;
        if (!c.on || !fast_latest(L->fast, j, &o)) continue;
        double enbw = 0.0;  // poles 2: the one-period mean as long as it is now, and one section
        fast_figures(L->fast->fs, c.poles, c.tau, o.L, &enbw, nullptr);
        r[0] = 1.0 + (o.valid ? 2.0 : 0.0);
        r[1] = o.x;
        r[2] = o.y;
        r[3] = std::sqrt(o.x * o.x + o.y * o.y);
        r[4] = std::atan2(o.y, o.x);
        r[5] = c.input;
        r[6] = c.ref;
        r[7] = c.tone;
        r[8] = c.harmonic;
        r[9] = c.ref == FAST_OSCILLATOR ? c.freq * c.harmonic : 0.0;
        r[10] = c.tau;
        r[11] = c.poles;
        r[12] = enbw;
        r[14] = static_cast<double>(o.index);
    }
    if (L->ctl != nullptr) {  // the controller: its state and its settings
        double* r = v + (kMaxDemods + kMaxPlls + kFastDemods) * kLockinColumns;
        CtlState st;
        CtlConfig cc;
        if (ctl_latest(L->ctl, &st, &cc)) {
            r[0] = st.flags;
            r[1] = st.measured;
            r[2] = st.error;
            r[3] = st.output;
            r[4] = cc.setpoint;
            r[5] = cc.kp;
            r[6] = cc.ki;
            r[7] = cc.demod;
            r[8] = cc.quantity;
            r[9] = cc.actuator;
            r[10] = cc.tone;
            r[11] = cc.out_min;
            r[12] = cc.out_max;
            r[13] = cc.slew;
            r[14] = static_cast<double>(st.index);
        }
    }
    b->kind = RES_LOCKIN;
    b->channels = kLockinRows;
    b->points = kLockinColumns;
    b->flags = 0;
    b->first_index = latest;
    b->end_index = k->next_index;
    b->sample_rate = L->fs;
    b->dx = 1.0 / rate;
    // Bytes 160 to 223 of the buffer header hold the lock-in stream's mapping name, 64 bytes with its terminating zero
    // (results_layout.h, the note on RES_LOCKIN, beside ResultBuffer).
    char* name = reinterpret_cast<char*>(b) + 160;
    std::memset(name, 0, 64);
    std::snprintf(name, 64, "%s", L->lockin_name);
    results_publish(L->res, L->lockin_slot, b);
    L->lockin_last_snapshot = k->next_index;
}

static void lockin_run(Live* L, const sample_t* data, uint64_t first, uint64_t count);

// Feed one piece to the bank and write its outputs into the lock-in stream; while the zoom runs, in parts of at most
// kZoomChunk frames, each part's tapped product into the zoom (zoom.h).
static void lockin_piece(Live* L, const sample_t* data, const DataPiece* pc) {
    if (pc->after_break) {
        lockin_restart(&L->lockin, pc->first_index);
        L->lockin_break_pending = true;
    }
    if (L->zoom == nullptr) {
        lockin_run(L, data, pc->first_index, pc->frames);
        return;
    }
    for (uint64_t done = 0; done < pc->frames;) {
        const uint64_t m = std::min<uint64_t>(pc->frames - done, kZoomChunk);
        lockin_run(L, data + done * L->channels, pc->first_index + done, m);
        zoom_feed(L->zoom, &L->lockin);
        done += m;
    }
}

static void lockin_run(Live* L, const sample_t* data, uint64_t first, uint64_t count) {
    uint32_t n = lockin_feed(&L->lockin, data, first, count, L->lockin_out, L->lockin_out_cap);
    StreamViews* s = L->lockin_stream;
    if (n == 0 || !s) return;
    const uint32_t ch = kLockinChannels;
    if (s->ring.channels != ch) return;
    if (n > ring_space(&s->ring)) {
        L->lockin_refused += n;
        L->lockin_break_pending = true;
        return;
    }
    // A batch is continuous at intervals of D capture frames. Publish at most K outputs with each block record
    // so the lossy reader's overwrite bound still holds after the processor has fallen behind. Each part, of at most
    // K and at most kLockinWriteChunk outputs (live.h), is copied into the frame buffer allocated with the bank, so
    // that nothing is allocated here, and written with its own record; m >= 1 while outputs remain, since K >= 1.
    const uint64_t K = s->hdr->largest_write_frames;
    const uint64_t part = std::min<uint64_t>(K, kLockinWriteChunk);
    float* frames = L->lockin_frames;
    for (uint32_t done = 0; done < n;) {
        const uint32_t m = static_cast<uint32_t>(std::min<uint64_t>(n - done, part));
        for (uint32_t i = 0; i < m; ++i)
            std::memcpy(&frames[static_cast<size_t>(i) * ch], L->lockin_out[done + i].xy, ch * sizeof(float));
        BlockRecord rec = {ring_write_count(&s->ring), L->lockin_out[done].index, 0, m,
                           L->lockin_break_pending ? static_cast<uint32_t>(BLK_SESSION_START) : 0u};
        blocks_append(&s->blocks, &rec);
        ring_write(&s->ring, frames, m);
        L->lockin_break_pending = false;
        done += m;
    }
}

// ---- the zoom spectrum (zoom.h) -------------------------------------------------------------------------------------

bool live_zoom_init(Live* L, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (slot >= h->slot_count || h->slots[slot].kind != RES_ZOOM ||
        static_cast<uint64_t>(h->slots[slot].max_channels) * h->slots[slot].max_points < kZoomValues)
        return false;
    L->zoom_slot = slot;
    L->zoom_ready = true;
    return true;
}

const char* live_zoom_set(Live* L, const ZoomSettings* s, uint64_t generation, bool check_band, bool* restarted,
                          char* buf, unsigned len) {
    if (restarted) *restarted = false;
    if (!L->zoom_ready) return "no zoom slot";
    if (!L->lockin_on) return "the lock-in is not running";
    if (const char* p = zoom_settings_problem(s, L->fs)) return p;
    // the band rule now, where the demodulator's centre is known (a PLL's once it tracks); later the zoom's state says
    const Demodulator* d = &L->lockin.d[s->demod];
    const bool known = d->enabled && (d->cfg.ref != REF_PLL ||
                                      (L->lockin.pll_on[d->cfg.pll] && L->lockin.pll[d->cfg.pll].state == PLL_TRACK));
    if (check_band && known) {
        if (const char* p = zoom_band_problem(lockin_ref_hz(&L->lockin, s->demod), L->fs, s->stages, buf, len))
            return p;
    }
    if (L->zoom != nullptr && zoom_same_record(&L->zoom->set, s)) {
        zoom_update(L->zoom, s);
        return nullptr;
    }
    zoom_destroy(L->zoom, &L->lockin, false);
    L->zoom = zoom_create(s, L->fs, L->res, L->zoom_slot, &L->lockin, generation);
    if (L->zoom == nullptr) return "no memory for the zoom";
    if (restarted) *restarted = true;
    return nullptr;
}

void live_zoom_off(Live* L) {
    if (L->zoom == nullptr) return;
    zoom_destroy(L->zoom, &L->lockin, true);
    L->zoom = nullptr;
}

void live_zoom_average(Live* L, ZoomAverageAction a) {
    if (L->zoom != nullptr) zoom_average(L->zoom, a);
}

// ---- the correlation page's averager (correlation.h) ----------------------------------------------------------------

bool live_corr_init(Live* L, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (slot >= h->slot_count || h->slots[slot].kind != RES_CORRELATION ||
        static_cast<uint64_t>(h->slots[slot].max_channels) * h->slots[slot].max_points < kCorrValues)
        return false;
    L->corr_slot = slot;
    L->corr_ready = true;
    return true;
}

// The averager's rows, or a result with no rows while it is off (results_layout.h, RES_CORRELATION).
static void publish_corr(Live* L) {
    ResultBuffer* b = results_begin(L->res, L->corr_slot);
    float* v = results_values(b);
    CorrResultInfo info = {};
    info.generation = L->corr_generation;
    info.offset_frames = std::nan("");
    uint32_t flags = L->filtered_active ? static_cast<uint32_t>(RESF_FILTERED) : 0u;
    Corr* c = L->corr;
    b->kind = RES_CORRELATION;
    b->channels = 1;
    b->trigger_time = 0.0;
    b->sample_rate = L->fs;
    b->dx = 1.0 / L->fs;
    if (c != nullptr) {
        const uint32_t lags = corr_lags(c->set.nfft, c->set.estimator);
        const uint32_t center = corr_center(c->set.nfft, c->set.estimator);
        corr_rows(c, v);
        info.rejected = c->rejected;
        info.output_lost = c->output_lost;
        if (c->uses_output && c->offset_known) info.offset_frames = c->offset;
        info.tag = c->set.tag;
        info.rows = c->n_rows;
        info.lags = lags;
        info.center = center;
        info.estimator = c->set.estimator;
        info.state = c->state;
        info.offset_source = c->set.offset;
        info.max_entries = corr_max_entries(c->set.nfft, c->set.estimator);
        if (corr_complete(c)) flags |= RESF_COMPLETE;
        if (c->held) flags |= RESF_HELD;
        b->points = c->n_rows * (lags + 1);
        b->x0 = -static_cast<double>(center) / L->fs;
        b->nfft = c->set.nfft;
        b->hop = c->set.hop;
        b->window = c->set.estimator == CORR_CIRCULAR ? WIN_HANN : WIN_RECT;
        b->segments = c->segments;
        b->average = c->set.average;
        b->average_count = c->set.average_count;
        b->equivalent_segments = corr_equivalent_records(c);
        b->first_index = c->acc_first_index;
        b->end_index = c->acc_end_index;
        L->corr_published_segments = c->segments;
        L->corr_last_end = c->acc_end_index;
        L->corr_pub_state = c->state;
    } else {
        info.state = CORR_OFF;
        b->points = 0;
        b->x0 = 0.0;
        b->nfft = 0;
        b->hop = 0;
        b->segments = 0;
        b->equivalent_segments = 0.0;
        b->first_index = b->end_index = 0;
        L->corr_pub_state = CORR_OFF;
    }
    b->flags = flags;
    std::memcpy(b->pad, &info, sizeof(info));  // the averager's own info at byte 152
    results_publish(L->res, L->corr_slot, b);
}

const char* live_corr_set(Live* L, const CorrSettings* s, double min_publish_s, uint64_t generation, bool offset_known,
                          double offset_frames, char* buf, unsigned len) {
    if (!L->corr_ready) return "no correlation slot";
    if (const char* p = corr_settings_problem(s, L->channels, buf, len)) return p;
    Corr* c = corr_create(s, L->fs, L->channels);
    if (c == nullptr) return "no memory for the correlation";
    corr_destroy(L->corr);
    L->corr = c;
    corr_set_offset(c, offset_known, offset_frames);
    L->corr_generation = generation;
    L->corr_min_publish = min_publish_s > 0.0 ? static_cast<uint64_t>(min_publish_s * L->fs) : 0;
    L->corr_published_segments = 0;
    L->corr_last_end = 0;
    L->corr_due = true;
    return nullptr;
}

void live_corr_off(Live* L) {
    if (L->corr == nullptr) return;
    corr_destroy(L->corr);
    L->corr = nullptr;
    if (L->corr_ready) publish_corr(L);  // a result with no rows: the page sees it off
}

void live_corr_average(Live* L, CorrAverageAction a) {
    if (L->corr == nullptr) return;
    if (a == CORR_AVG_CLEAR) {
        corr_clear(L->corr);
        corr_hold(L->corr, false);
        L->corr_published_segments = 0;
        L->corr_last_end = 0;
    } else {
        corr_hold(L->corr, a == CORR_AVG_STOP);
    }
    L->corr_due = true;  // held: the average, flagged, goes out once; cleared: the empty rows
}

void live_corr_offset(Live* L, bool known, double frames) {
    if (L->corr == nullptr) return;
    if (corr_set_offset(L->corr, known, frames)) {
        L->corr_published_segments = 0;
        L->corr_last_end = 0;
        L->corr_due = true;
    }
}

// Publish the meters' last completed interval: one row per channel (meters.h, MeterColumn).
static void publish_meters(Live* L) {
    const MeterBank* m = &L->meters;
    ResultBuffer* b = results_begin(L->res, L->meters_slot);
    std::memcpy(results_values(b), m->row, sizeof(float) * m->channels * kMeterColumns);
    b->kind = RES_METERS;
    b->channels = m->channels;
    b->points = kMeterColumns;
    b->flags = L->filtered_active ? static_cast<uint32_t>(RESF_FILTERED) : 0u;
    b->end_index = m->published_end;
    const uint64_t n = m->interval_frames;
    b->first_index = m->published_end > n ? m->published_end - n : 0;
    b->sample_rate = L->fs;
    b->dx = m->interval_s;
    results_publish(L->res, L->meters_slot, b);
}

bool live_meters_init(Live* L, uint32_t meters_slot, double interval_s) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (meters_slot >= h->slot_count || h->slots[meters_slot].kind != RES_METERS ||
        h->slots[meters_slot].max_channels < L->channels || h->slots[meters_slot].max_points < kMeterColumns)
        return false;
    if (!meters_init(&L->meters, L->fs, L->channels, interval_s > 0.0 ? interval_s : 0.1)) return false;
    L->meters_slot = meters_slot;
    L->meters_on = interval_s > 0.0;
    return true;
}

void live_meters_set(Live* L, double interval_s) {
    if (L->meters.fs <= 0.0) return;
    if (interval_s > 0.0) {
        meters_set_interval(&L->meters, interval_s);
        L->meters_on = true;
    } else {
        L->meters_on = false;
    }
}

void live_meters_reset(Live* L) {
    if (L->meters.fs > 0.0) meters_reset(&L->meters);
}

void live_meters_peaks(Live* L, uint32_t method) {
    if (L->meters.fs > 0.0) meters_set_peaks(&L->meters, method);
}

void live_meters_harmonics(Live* L, bool on, HarmonicsWindow window) {
    if (L->meters.fs > 0.0) meters_harmonics_set(&L->meters, on, window);
}

void live_meters_harmonics_reference(Live* L, bool playing, const DemodRef* ref, uint64_t change_index,
                                     uint64_t quiet_frames) {
    if (L->meters.fs > 0.0) meters_harmonics_reference(&L->meters, playing, ref, change_index, quiet_frames);
}

// Count one trace into the persistence picture: its frames from the ring (each channel's, up to the picture's), or
// nothing when they overlap the trace counted before (no copy is made then), were overwritten or contain a break.
static void persist_trace(Live* L, const ScopeTrace& t) {
    Persist* p = &L->persist;
    if (t.first_index < p->last_end) {
        ++p->skipped;
        return;
    }
    const bool broken = L->last_break != UINT64_MAX && L->last_break > t.first_index &&
                        L->last_break < t.first_index + t.frames;
    LossyCopy c = {};
    if (!broken) {
        const uint64_t K = L->in->hdr->largest_write_frames;
        c = ring_copy_lossy(&L->in->ring, t.first_index, t.frames, K, L->trace);
    }
    if (broken || c.frames != t.frames || c.first_index != t.first_index) {
        ++L->persist_lost;
        return;
    }
    if (persist_add(p, L->trace, L->channels, t.first_index, t.frames, t.trigger_time, L->scope.cfg.pre_frames,
                    L->scope.cfg.span, L->fs))
        L->persist_dirty = true;
}

// Publish the persistence picture: each channel's bytes, then the metadata at byte 152 (PersistResultInfo). The bytes
// are those of fade 1, and the fade at this moment goes beside them: the fade is one factor for every pixel, which the
// page applies through its colour tables and continues between pictures (interfaces.md, Sections 24.4 and 24.5).
static void publish_persist(Live* L, uint64_t newest) {
    const Persist* p = &L->persist;
    const uint32_t W = p->cfg.width, H = p->cfg.height;
    const double fade = persist_fade(p, static_cast<double>(newest) / L->fs);
    ResultBuffer* b = results_begin(L->res, L->persist_slot);
    uint8_t* v = reinterpret_cast<uint8_t*>(results_values(b));
    for (uint32_t c = 0; c < p->channels; ++c) persist_encode(p, c, 1.0, v + static_cast<uint64_t>(c) * W * H);
    uint32_t flags = 0;
    if (L->filtered_active) flags |= RESF_FILTERED;
    if (L->scope.stopped) flags |= RESF_STOPPED;
    b->kind = RES_PERSIST;
    b->channels = p->channels;
    b->points = W * H / 4;
    b->flags = flags;
    b->first_index = 0;
    b->end_index = p->last_end;
    b->trigger_time = 0.0;
    const double span = static_cast<double>(L->scope.cfg.span);
    b->x0 = -static_cast<double>(L->scope.cfg.pre_frames) / L->fs;
    b->dx = span / W / L->fs;
    b->sample_rate = L->fs;
    b->trigger_channel = L->scope_set.scope.trigger.channel;
    b->trace_frames = L->scope.cfg.span;
    PersistResultInfo info = {};
    info.width = W;
    info.height = H;
    info.flags = p->cfg.flags;
    info.generation = p->generation;
    info.records = p->records;
    info.skipped = p->skipped + L->persist_lost;
    info.length = p->cfg.length > 0.0 ? p->cfg.length : 0.0;
    info.fade = fade;
    info.tag = L->persist_tag;
    info.dropped = L->scope.dropped;
    info.frames_held = persist_held(p, static_cast<double>(newest) / L->fs);  // the traces it holds (plan Section 81)
    persist_rows(p, &info.first_row, &info.end_row);
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(L->res, L->persist_slot, b);
    L->persist_last = newest;
    L->persist_due = false;
    L->persist_dirty = false;
    L->persist_last_fade = fade;
}

// The X-Y picture: one picture of W H bytes, then the metadata at byte 152 (PersistResultInfo), as publish_persist
// writes them; x0 and dx give X's range, the left of the first column and the width of one (FS).
static void publish_xy_persist(Live* L, uint64_t newest) {
    const Persist* p = &L->xy;
    const uint32_t W = p->cfg.width, H = p->cfg.height;
    const double fade = persist_fade(p, static_cast<double>(newest) / L->fs);
    ResultBuffer* b = results_begin(L->res, L->xy_slot);
    persist_encode(p, 0, 1.0, reinterpret_cast<uint8_t*>(results_values(b)));
    b->kind = RES_XY_PERSIST;
    b->channels = 1;
    b->points = W * H / 4;
    b->flags = L->filtered_active ? RESF_FILTERED : 0u;
    b->first_index = 0;
    b->end_index = p->last_end;
    b->trigger_time = 0.0;
    b->x0 = p->cfg.x_min;
    b->dx = (static_cast<double>(p->cfg.x_max) - p->cfg.x_min) / W;
    b->sample_rate = L->fs;
    b->trigger_channel = 0;
    b->trace_frames = 0;
    PersistResultInfo info = {};
    info.width = W;
    info.height = H;
    info.flags = p->cfg.flags;
    info.generation = p->generation;
    info.records = p->records;
    info.length = p->cfg.length > 0.0 ? p->cfg.length : 0.0;
    info.fade = fade;
    info.tag = L->xy_tag;
    info.frames_held = persist_xy_held(p);
    persist_rows(p, &info.first_row, &info.end_row);
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(L->res, L->xy_slot, b);
    L->xy_last = newest;
    L->xy_due = false;
    L->xy_dirty = false;
}

// ---- the recording trigger (rec_trigger.h; recording.md, Section 7) ----

bool live_rec_trigger_init(Live* L, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (slot >= h->slot_count || h->slots[slot].kind != RES_REC_TRIGGER || h->slots[slot].max_channels < 1 ||
        h->slots[slot].max_points < 4 * kRecTrigRecords)
        return false;
    L->rectrig_slot = slot;
    L->rectrig_ready = true;
    return true;
}

bool live_set_rec_trigger(Live* L, const TriggerConfig* cfg, uint64_t min_gap, uint64_t generation) {
    if (!L->rectrig_ready || cfg->channel >= L->channels) return false;
    rec_trig_set(&L->rectrig, cfg, min_gap, generation);
    L->rectrig_due = true;
    return true;
}

void live_rec_trigger_reconfigure(Live* L, const TriggerConfig* cfg) {
    if (!L->rectrig_ready || !L->rectrig.on || cfg->channel >= L->channels) return;
    rec_trig_reconfigure(&L->rectrig, cfg);
    L->rectrig_due = true;
}

void live_rec_trigger_off(Live* L) {
    if (!L->rectrig_ready) return;
    rec_trig_off(&L->rectrig);
    L->rectrig_due = true;
}

// The slot (results_layout.h, RES_REC_TRIGGER): the newest records, oldest first, and the setting in the info.
static void publish_rec_trigger(Live* L, uint64_t newest) {
    const RecTrigger* t = &L->rectrig;
    ResultBuffer* b = results_begin(L->res, L->rectrig_slot);
    // the header's fields after seq and number are this slot's alone: cleared, then the ones it uses filled
    // (seq and number are the first two 64-bit fields of ResultBuffer, bytes 0 to 15, results_layout.h)
    std::memset(reinterpret_cast<uint8_t*>(b) + 16, 0, kResultBufferHeaderBytes - 16);
    const uint64_t n = t->count < kRecTrigRecords ? t->count : kRecTrigRecords;
    double* v = reinterpret_cast<double*>(results_values(b));
    for (uint64_t i = 0; i < n; ++i) {
        const RecTrigRecord& r = rec_trig_record(t, t->count - n + 1 + i);
        v[2 * i] = r.first;
        v[2 * i + 1] = r.last;
    }
    b->kind = RES_REC_TRIGGER;
    b->channels = 1;
    b->points = static_cast<uint32_t>(2 * n);
    b->flags = L->filtered_active ? static_cast<uint32_t>(RESF_FILTERED) : 0u;
    b->first_index = t->start_index;
    b->end_index = t->scanned_end;
    b->trigger_time = n > 0 ? rec_trig_record(t, t->count).last : -1.0;
    b->sample_rate = L->fs;
    b->trigger_channel = t->det.cfg.channel;
    const TriggerConfig& c = t->det.cfg;
    RecTriggerResultInfo info = {};
    info.count = t->count;
    info.triggers = t->triggers;
    info.generation = t->generation;
    info.min_gap = t->min_gap;
    info.on = t->on ? 1u : 0u;
    info.type = c.type;
    info.channel = c.channel;
    info.slope = c.slope;
    info.level = c.level;
    info.hysteresis = c.hysteresis;
    info.low = c.low;
    info.high = c.high;
    info.width_min_s = c.width_min / L->fs;
    info.width_max_s = c.width_max / L->fs;
    info.sub = c.type == TRIG_WINDOW ? static_cast<uint32_t>(c.window_when) : static_cast<uint32_t>(c.pulse);
    info.negative = c.negative;
    std::memcpy(b->pad, &info, sizeof(info));
    results_publish(L->res, L->rectrig_slot, b);
    L->rectrig_pub_count = t->count;
    L->rectrig_pub_triggers = t->triggers;
    // published again at the latest 50 ms (fs / 20 frames) of capture later, the rate recording.md, Section 7.10, chose
    // so that an armed recorder (reading every 30 ms) sees the scanned end move
    L->rectrig_next = newest + static_cast<uint64_t>(L->fs / 20.0);
    L->rectrig_due = false;
}

uint64_t live_missed_frames(const Live* L) {
    return L->reader.missed_total + (L->raw_separate ? L->raw_reader.missed_total : 0);
}

// The lost frames into the results mapping's header, when they changed (framework_plan.md, Section 134.4).
static void publish_missed(Live* L) {
    const uint64_t missed = live_missed_frames(L);
    if (missed == L->missed_published) return;
    static_cast<ResultsHeader*>(L->res)->analysis_missed_frames.store(missed, std::memory_order_relaxed);
    L->missed_published = missed;
}

void live_reset_missed(Live* L) {
    L->reader.missed_total = 0;
    if (L->raw_separate) L->raw_reader.missed_total = 0;
    publish_missed(L);
}

uint64_t live_take_lag(Live* L) {
    const uint64_t lag = L->lag_max;
    L->lag_max = 0;
    return lag;
}

static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {
    if (!trace.triggered || !L->spectrum_on || !L->welch_ready || !L->spectrum_triggered || L->trig_spec_pending)
        return;
    // Start on the first complete sample at or after the interpolated crossing, independent of the scope pretrigger;
    // the vector average rotates the frame back by the fraction between them (plan Section 52).
    // The segment starts at ceil(t), d = ceil(t) - t frames after the trigger, 0 <= d < 1. By the DFT's shift theorem
    // a segment that holds s(n + d) has the transform S_k e^{+i 2 pi k d / N} for a component at bin k, so multiplying
    // bin k by e^{-i 2 pi k d / N} brings every segment to the trigger before the complex average (framework_plan.md,
    // Section 52.3, Eq. 215; the rotation itself is spectrum.cpp's, welch_set_shift).
    L->trig_spec_start = static_cast<uint64_t>(std::ceil(trace.trigger_time));
    L->trig_spec_shift = static_cast<double>(L->trig_spec_start) - trace.trigger_time;
    L->trig_spec_pending = true;
}

uint32_t live_poll(Live* L) {
    uint32_t published = 0;
    // How far the input this poll begins with lags the newest frame written: a few milliseconds' worth while the
    // thread keeps up; the engine's console names a lag beyond a second (framework_plan.md, Section 134.4)
    if (L->reader.started) {
        const uint64_t w = L->in->ring.counts->write_count.load(std::memory_order_acquire);
        const uint64_t lag = w > L->reader.next_index ? w - L->reader.next_index : 0;
        if (lag > L->lag_max) L->lag_max = lag;
    }
    if (L->raw_separate) {  // the lock-in reads the raw stream (it bypasses the input filter)
        ReadResult rr = reader_poll(&L->raw_reader);
        for (uint32_t p = 0; p < rr.n_pieces && L->lockin_on; ++p) {
            const DataPiece* pc = &rr.pieces[p];
            lockin_piece(L, L->raw_reader.buf + (pc->first_index - rr.first_index) * L->channels, pc);
        }
    }
    ReadResult r = reader_poll(&L->reader);
    const uint64_t newest = r.first_index + r.frames;
    publish_missed(L);
    const uint32_t ch = L->channels;
    ScopeTrace t, last = {};
    bool have_last = false;
    // The scope sees the stream end kScopeMargin frames before the newest frame, so that each trace's frames after its
    // end are in the ring when it is published with them (publish_scope; framework_plan.md, Section 155.11).
    const uint64_t scope_newest = newest > kScopeMargin ? newest - kScopeMargin : 0;
    // Every trace the scope gives is counted into the persistence picture; only the newest of the call is published as
    // the scope's trace (a page shows only the newest anyway), and the triggered spectrum takes that one, so that the
    // spectrum and the trace on the page come from the same event.
    auto take = [&](const ScopeTrace& tr) {
        if (L->persist_on) persist_trace(L, tr);
        // the average's triggers wait for the frames of their records (plan Section 52)
        // in a queue of 64 (a design choice, framework_plan.md, Section 52.2); a trigger that finds it full is counted
        // as skipped
        if (L->savg_ready && scope_average_on(&L->savg) && tr.triggered) {
            if (L->savg_q_count < 64) {
                L->savg_queue[(L->savg_q_head + L->savg_q_count) % 64] = tr.trigger_time;
                ++L->savg_q_count;
            } else {
                ++L->savg.skipped;
            }
        }
        last = tr;
        have_last = true;
    };
    for (uint32_t p = 0; p < r.n_pieces; ++p) {
        const DataPiece* pc = &r.pieces[p];
        const sample_t* data = L->reader.buf + (pc->first_index - r.first_index) * ch;
        if (pc->after_break) L->last_break = pc->first_index;
        if (L->spectrum_on && L->welch_ready && !L->spectrum_triggered) {
            if (pc->after_break) welch_break(&L->welch);
            // The latest-frame mode publishes the first segment ending min_publish_frames after the end last published
            // (below); the segments ending before it would be overwritten unseen, so they are not transformed
            // (framework_plan.md, Section 104; performance_review.md, C1).
            L->welch.skip_before =
                L->welch.cfg.average == AVG_NONE && L->min_publish_frames > 0 && L->last_spectrum_end > 0
                    ? L->last_spectrum_end + L->min_publish_frames
                    : 0;
            L->welch.skip_ahead = L->welch.cfg.average == AVG_NONE && L->min_publish_frames > 0;
            welch_feed(&L->welch, data, pc->frames, pc->first_index);
        }
        if (L->corr != nullptr) {  // the correlation page's averager takes the pieces the spectrum takes
            Corr* c = L->corr;
            if (pc->after_break) corr_break(c);
            // latest-record mode, as the spectrum's: the records ending before the next publication go untransformed
            const bool latest = c->set.average == AVG_NONE && L->corr_min_publish > 0;
            c->skip_before = latest && L->corr_last_end > 0 ? L->corr_last_end + L->corr_min_publish : 0;
            c->skip_ahead = latest;
            corr_feed(c, data, pc->frames, pc->first_index, L->out);
        }
        if (L->lockin_on && !L->raw_separate) lockin_piece(L, data, pc);
        // the X-Y picture: every frame, the piece joined to the one before unless a break lies between them
        if (L->xy_on && persist_add_xy(&L->xy, data, ch, pc->first_index, pc->frames,
                                       static_cast<double>(pc->first_index + pc->frames) / L->fs, !pc->after_break))
            L->xy_dirty = true;
        if (L->meters_on && meters_feed(&L->meters, data, pc->first_index, pc->frames, pc->after_break) > 0) {
            publish_meters(L);
            ++published;
        }
        if (L->rectrig.on)  // the recording trigger, on the same frames as the scope (recording.md, Section 7)
            rec_trig_feed(&L->rectrig, data + L->rectrig.det.cfg.channel, ch, pc->first_index, pc->frames,
                          !pc->after_break);
        if (L->scope_on) {  // the piece's triggers, then every trace that is ready (scope_feed gives one per call)
            const uint32_t tc = L->scope_set.scope.trigger.channel;
            const uint64_t end = pc->first_index + pc->frames;
            bool got =
                scope_feed(&L->scope, data + tc, ch, pc->first_index, pc->frames, !pc->after_break, scope_newest, &t);
            while (got) {
                take(t);
                got = scope_feed(&L->scope, nullptr, 1, end, 0, true, scope_newest, &t);
            }
        }
    }
    if (L->scope_on) {  // traces whose post-trigger frames have now arrived, or an auto or free-running trace
        while (scope_feed(&L->scope, nullptr, 1, newest, 0, true, scope_newest, &t)) take(t);
    }
    // the recording trigger's slot: after a setting, at each new trigger, and at least every 50 ms of capture while on,
    // so that its scanned end keeps up (an armed recorder ends an event only once the end has been scanned)
    if (L->rectrig_ready && (L->rectrig_due || (L->rectrig.on && (L->rectrig.count != L->rectrig_pub_count ||
                                                                  L->rectrig.triggers != L->rectrig_pub_triggers ||
                                                                  newest >= L->rectrig_next)))) {
        publish_rec_trigger(L, newest);
        ++published;
    }
    const bool averaging = L->savg_ready && scope_average_on(&L->savg);
    if (averaging) {  // the records whose frames have arrived: copied, resampled and added
        const uint64_t K = L->in->hdr->largest_write_frames;
        const uint64_t need = scope_average_record_frames(&L->savg);
        while (L->savg_q_count > 0) {
            const double tt = L->savg_queue[L->savg_q_head];
            const double t0 = tt - static_cast<double>(L->savg.pre);
            const uint64_t first = scope_average_first_frame(&L->savg, tt);
            if (newest < first + need) break;  // its last frames are still to come
            L->savg_q_head = (L->savg_q_head + 1) % 64;
            --L->savg_q_count;
            // the record's first frame, floor(t0) - kAvgHalf + 1, would lie before frame 0 (scope_average_first_frame)
            const bool too_early = std::floor(t0) < static_cast<double>(kAvgHalf - 1);
            const bool broken = L->last_break != UINT64_MAX && L->last_break > first && L->last_break < first + need;
            LossyCopy c = {};
            if (!too_early && !broken) c = ring_copy_lossy(&L->in->ring, first, need, K, L->savg_rec);
            if (too_early || broken || c.frames != need || c.first_index != first) {
                if (!L->savg.held && !scope_average_complete(&L->savg)) ++L->savg.skipped;
                continue;
            }
            if (scope_average_add(&L->savg, L->savg_rec, tt)) {
                L->savg_dirty = true;
                L->savg_last_trigger = tt;
            }
        }
        // Single with a linear count: armed again until the average is complete
        if (L->scope.cfg.mode == TRIG_SINGLE && L->scope.stopped && L->savg.mode == SAVG_LINEAR && L->savg.count > 0 &&
            !L->savg.held && !scope_average_complete(&L->savg))
            scope_arm(&L->scope);
    }
    if (averaging && L->savg.records > 0) {
        // the average in place of the traces, at most 30 times a second of capture (the full rate at most 10)
        // (the contract of interfaces.md, Section 31.1; both rates are design choices: fs / 30 and fs / 10 frames)
        if (L->savg_force || (L->savg_dirty && newest >= L->savg_next_view)) {
            const bool full = L->savg_force || newest >= L->savg_next_full || scope_average_complete(&L->savg);
            publish_average(L, full);
            ++published;
            L->savg_dirty = false;
            L->savg_force = false;
            L->savg_next_view = newest + static_cast<uint64_t>(L->fs / 30.0);
            if (full) L->savg_next_full = newest + static_cast<uint64_t>(L->fs / 10.0);
        }
        if (have_last) queue_triggered_spectrum(L, last);
    } else if (have_last) {
        publish_scope(L, &last);
        ++published;
        queue_triggered_spectrum(L, last);
        L->savg_force = false;
    }
    if (L->persist_on) {
        // A snapshot after a setting or a clear, and then at most at the rate while traces come in. A picture that
        // only fades (a length in seconds, no new trace) is not published again: the page fades the latest one
        // itself from the fade it carries, and stops redrawing once its brightest pixel lies below half a step of
        // 255, which was this rule's own stop (interfaces.md, Sections 24.4 and 24.5).
        if (L->persist_due || (L->persist_dirty && newest >= L->persist_last + L->persist_every)) {
            // The pictures keep their schedule: the next is due one interval after this one was due, not after the
            // round that published it, so that rounds coarser than the interval do not stretch it (on Windows'
            // 15.6 ms rounds 30 a second asked for gave 22); after a setting, or a pause in the traces, the schedule
            // starts again from now.
            // On schedule means this picture comes less than two intervals after the last one was due, so the next is
            // due one interval after that; a picture later than that (a pause in the traces) starts the schedule again
            // from now, so that a pause does not release a burst of pictures to catch up.
            const bool on_schedule = !L->persist_due && newest < L->persist_last + 2 * L->persist_every;
            const uint64_t due_at = L->persist_last + L->persist_every;
            publish_persist(L, newest);
            if (on_schedule) L->persist_last = due_at;
            ++published;
        }
    }
    if (L->xy_on && (L->xy_due || (L->xy_dirty && newest >= L->xy_last + L->xy_every))) {
        // the scope persistence's schedule (above): the next picture due one interval after this one was due
        const bool on_schedule = !L->xy_due && newest < L->xy_last + 2 * L->xy_every;
        const uint64_t due_at = L->xy_last + L->xy_every;
        publish_xy_persist(L, newest);
        if (on_schedule) L->xy_last = due_at;
        ++published;
    }
    if (L->spectrum_on && L->welch_ready && L->spectrum_triggered && L->trig_spec_pending) {
        const uint32_t nfft = L->welch.cfg.nfft;
        if (newest >= L->trig_spec_start + nfft) {
            L->trig_spec_pending = false;
            const bool broken = (L->last_break != UINT64_MAX && L->last_break > L->trig_spec_start &&
                                 L->last_break < L->trig_spec_start + nfft);
            if (!broken) {
                const uint64_t K = L->in->hdr->largest_write_frames;
                LossyCopy c = ring_copy_lossy(&L->in->ring, L->trig_spec_start, nfft, K, L->trig_spec_buf);
                if (c.frames == nfft && c.first_index == L->trig_spec_start) {
                    welch_break(&L->welch);
                    welch_set_shift(&L->welch, L->trig_spec_shift);
                    // Published when the trigger's segment entered the average or was left out for a clipped
                    // sample: a completed or held average adds nothing at a trigger and went out once already, as
                    // on the untriggered path (framework_plan.md, Section 134.4)
                    const uint64_t rejected = L->welch.rejected;
                    const uint32_t added = welch_feed(&L->welch, L->trig_spec_buf, nfft, L->trig_spec_start);
                    if (L->welch.segments > 0 && (added > 0 || L->welch.rejected != rejected)) {
                        publish_spectrum(L);
                        ++published;
                    }
                }
            }
        }
    }
    // A completed linear average goes out at once: it adds no more segments, so its end would never pass the
    // publication interval again (performance_review.md, "Suggested optimizations", C3).
    if (L->spectrum_on && L->welch_ready && !L->spectrum_triggered && L->welch.segments > 0 &&
        (L->welch.segments != L->published_segments || L->welch.cfg.average == AVG_NONE) &&
        L->welch.acc_end_index != L->last_spectrum_end &&
        (L->min_publish_frames == 0 || welch_complete(&L->welch) ||
         L->welch.acc_end_index >= L->last_spectrum_end + L->min_publish_frames)) {
        publish_spectrum(L);
        ++published;
    }
    // the lock-in snapshot at most ten times a second of capture (live.h, live_lockin_init; fs / 10 frames, a design
    // choice)
    if (L->lockin_on && L->lockin.next_index >= L->lockin_last_snapshot + static_cast<uint64_t>(L->fs / 10.0)) {
        live_lockin_snapshot(L);
        ++published;
    }
    // The correlation page's averager, as the spectrum: new records at most once every corr_min_publish frames, a
    // completed linear average at once, and after a setting, a hold, a clear, a new offset or a change of its state.
    if (L->corr_ready && L->corr != nullptr) {
        const Corr* c = L->corr;
        const bool fresh = c->segments > 0 &&
                           (c->segments != L->corr_published_segments || c->set.average == AVG_NONE) &&
                           c->acc_end_index != L->corr_last_end &&
                           (L->corr_min_publish == 0 || corr_complete(c) ||
                            c->acc_end_index >= L->corr_last_end + L->corr_min_publish);
        if (L->corr_due || fresh || c->state != L->corr_pub_state) {
            publish_corr(L);
            ++published;
            L->corr_due = false;
        }
    }
    return published;
}
