#include "live.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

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
    L->trace = static_cast<float*>(std::malloc(static_cast<size_t>(max_trace_frames) * L->channels * sizeof(float)));
    L->bins = static_cast<double*>(std::malloc((max_nfft / 2 + 1) * sizeof(double)));
    L->cross = static_cast<double*>(std::malloc(2 * (max_nfft / 2 + 1) * sizeof(double)));
    return L->trace && L->bins && L->cross;
}

void live_free(Live* L) {
    reader_free(&L->reader);
    std::free(L->trace);
    std::free(L->bins);
    std::free(L->cross);
    if (L->welch_ready) welch_free(&L->welch);
    std::memset(L, 0, sizeof(*L));
}

bool live_set_scope(Live* L, const LiveScopeSettings* s) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (s->scope.span < 2 || s->scope.span > L->max_trace_frames || s->max_points < 2 ||
        s->max_points > h->slots[L->scope_slot].max_points || s->scope.trigger.channel >= L->channels)
        return false;
    L->scope_set = *s;
    scope_init(&L->scope, &s->scope);
    L->scope_on = true;
    return true;
}

void live_scope_arm(Live* L) { scope_arm(&L->scope); }
void live_scope_off(Live* L) { L->scope_on = false; }

bool live_set_spectrum(Live* L, const WelchConfig* cfg, SpectrumScaling scaling, uint64_t min_publish_frames) {
    if (cfg->nfft < 16 || cfg->nfft > L->max_nfft || cfg->hop == 0 || cfg->hop > cfg->nfft) return false;
    WelchConfig c = *cfg;
    c.channels = L->channels;
    c.sample_rate = L->fs;
    if (L->welch_ready) welch_free(&L->welch);
    L->welch_ready = welch_init(&L->welch, &c);
    if (!L->welch_ready) return false;
    L->scaling = scaling;
    L->min_publish_frames = min_publish_frames;
    L->published_segments = 0;
    L->last_spectrum_end = 0;  // a restarted average publishes even over the same frames
    L->spectrum_on = true;
    return true;
}

void live_spectrum_clear(Live* L) {
    if (L->welch_ready) welch_clear(&L->welch);
    L->published_segments = 0;
    L->last_spectrum_end = 0;
}

void live_spectrum_off(Live* L) { L->spectrum_on = false; }

bool live_spectrum_cross(Live* L, CrossForm form, uint32_t a, uint32_t b) {
    if (!L->welch_ready) return false;
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (form != CROSS_OFF && h->slots[L->spectrum_slot].max_channels < L->channels + 1) return false;
    if (!welch_set_cross(&L->welch, form, a, b)) return false;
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

static void publish_scope(Live* L, const ScopeTrace* t) {
    const uint32_t ch = L->channels;
    const uint64_t K = L->in->hdr->largest_write_frames;
    LossyCopy c = ring_copy_lossy(&L->in->ring, t->first_index, t->frames, K, L->trace);
    if (c.frames == 0 || c.first_index != t->first_index) return;  // the trace's start was already overwritten
    const uint64_t frames = c.frames;
    ResultBuffer* b = results_begin(L->res, L->scope_slot);
    float* v = results_values(b);
    const uint32_t maxp = L->scope_set.max_points;
    uint32_t points, flags = 0;
    double dx;
    if (frames <= maxp) {
        points = static_cast<uint32_t>(frames);
        for (uint32_t k = 0; k < ch; ++k)
            for (uint64_t i = 0; i < frames; ++i) v[k * points + i] = L->trace[i * ch + k];
        dx = 1.0 / L->fs;
    } else {
        // Minimum-maximum pairs: pair j covers frames [j * frames / pairs, (j + 1) * frames / pairs).
        const uint32_t pairs = maxp / 2;
        points = 2 * pairs;
        for (uint32_t k = 0; k < ch; ++k) {
            for (uint32_t j = 0; j < pairs; ++j) {
                uint64_t a = j * frames / pairs, e = (j + 1) * frames / pairs;
                if (e <= a) e = a + 1;
                float lo = L->trace[a * ch + k], hi = lo;
                for (uint64_t i = a + 1; i < e; ++i) {
                    float x = L->trace[i * ch + k];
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
    if (t->triggered) flags |= RESF_TRIGGERED;
    if (L->scope.stopped) flags |= RESF_STOPPED;
    if (L->last_break != UINT64_MAX && L->last_break > t->first_index && L->last_break < t->first_index + frames)
        flags |= RESF_BREAK;
    b->kind = RES_SCOPE;
    b->channels = ch;
    b->points = points;
    b->flags = flags;
    b->first_index = t->first_index;
    b->end_index = t->first_index + frames;
    b->trigger_time = t->trigger_time;
    b->x0 = (static_cast<double>(t->first_index) - t->trigger_time) / L->fs;
    b->dx = dx;
    b->sample_rate = L->fs;
    b->trigger_channel = L->scope_set.scope.trigger.channel;
    b->trace_frames = frames;
    results_publish(L->res, L->scope_slot, b);
}

static void publish_spectrum(Live* L) {
    Welch* w = &L->welch;
    const uint32_t ch = L->channels, bins = welch_bins(w);
    ResultBuffer* b = results_begin(L->res, L->spectrum_slot);
    float* v = results_values(b);
    for (uint32_t k = 0; k < ch; ++k) {
        if (L->scaling == SCALE_DENSITY_DB) welch_density(w, k, L->bins);
        else welch_power(w, k, L->bins);
        for (uint32_t i = 0; i < bins; ++i) {
            double p = L->scaling == SCALE_DENSITY_DB ? L->bins[i] : 2.0 * L->bins[i];
            v[k * bins + i] = static_cast<float>(p > 1e-30 ? 10.0 * std::log10(p) : -300.0);
        }
    }
    uint32_t rows = ch, flags = welch_complete(w) ? RESF_COMPLETE : 0u;
    if (w->held) flags |= RESF_HELD;
    if (w->cross_form != CROSS_OFF) {
        // The cross row: |G_ab| or max(Re G_ab, 0+), in the same scaling as the channels' rows.
        const bool density = L->scaling == SCALE_DENSITY_DB;
        welch_cross(w, density, L->cross);
        for (uint32_t i = 0; i < bins; ++i) {
            const double re = L->cross[2 * i], im = L->cross[2 * i + 1];
            double g = w->cross_form == CROSS_MAGNITUDE ? std::sqrt(re * re + im * im) : re;
            if (!density) g *= 2.0;
            v[ch * bins + i] = static_cast<float>(g > 1e-30 ? 10.0 * std::log10(g) : -300.0);
        }
        rows = ch + 1;
        flags |= RESF_CROSS;
    }
    b->kind = RES_SPECTRUM;
    b->channels = rows;
    b->points = bins;
    b->flags = flags;
    b->cross_form = w->cross_form;
    b->cross_a = w->cross_a;
    b->cross_b = w->cross_b;
    b->hop = w->cfg.hop;
    b->equivalent_segments = welch_equivalent_segments(w);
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

uint32_t live_poll(Live* L) {
    uint32_t published = 0;
    ReadResult r = reader_poll(&L->reader);
    const uint64_t newest = r.first_index + r.frames;
    const uint32_t ch = L->channels;
    ScopeTrace t;
    for (uint32_t p = 0; p < r.n_pieces; ++p) {
        const DataPiece* pc = &r.pieces[p];
        const sample_t* data = L->reader.buf + (pc->first_index - r.first_index) * ch;
        if (pc->after_break) L->last_break = pc->first_index;
        if (L->spectrum_on && L->welch_ready) {
            if (pc->after_break) welch_break(&L->welch);
            welch_feed(&L->welch, data, pc->frames, pc->first_index);
        }
        if (L->scope_on) {
            const uint32_t tc = L->scope_set.scope.trigger.channel;
            if (scope_feed(&L->scope, data + tc, ch, pc->first_index, pc->frames, !pc->after_break, newest, &t)) {
                publish_scope(L, &t);
                ++published;
            }
        }
    }
    if (L->scope_on) {  // a trace whose post-trigger frames have now arrived, or an auto or free-running trace
        if (scope_feed(&L->scope, nullptr, 1, newest, 0, true, newest, &t)) {
            publish_scope(L, &t);
            ++published;
        }
    }
    if (L->spectrum_on && L->welch_ready && L->welch.segments > 0 &&
        (L->welch.segments != L->published_segments || L->welch.cfg.average == AVG_NONE) &&
        L->welch.acc_end_index != L->last_spectrum_end &&
        (L->min_publish_frames == 0 || L->welch.acc_end_index >= L->last_spectrum_end + L->min_publish_frames)) {
        publish_spectrum(L);
        ++published;
    }
    return published;
}
