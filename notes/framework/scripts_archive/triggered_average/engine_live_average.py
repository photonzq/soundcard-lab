"""The scope's triggered average and the vector spectrum in the live processor, engine/src/live.cpp
(framework_plan.md, Section 52).

- live_savg_init, live_scope_average, live_scope_average_hold, live_scope_average_restart.
- live_set_scope starts the average again when the trigger, the span or the position change (not for a new pixel
  count), and the scope takes every non-overlapping trigger while the persistence or the average is on.
- live_poll queues each triggered trace's trigger time; once the frames of its record have arrived (kAvgHalf beyond
  the trace) the record is copied from the ring, resampled and added, or counted as skipped for a break or frames
  overwritten. While the average has records the scope's slot holds it (RESF_AVERAGED, at most 30 times a second of
  capture), and slot 9 the full-rate average (at most 10 times a second); ScopeResultInfo goes with both.
- publish_scope is split so that a trace or the average go out through the same reduction.
- Single with a linear count: the scope is armed again until the average is complete.
- The triggered spectrum gives its frame's fractional offset from the trigger to the Welch average (welch_set_shift);
  the vector average needs the triggered spectrum and is switched off otherwise.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The file keeps its line ends.

Usage: python engine_live_average.py <repository root>
"""
import sys
from pathlib import Path

PUBLISH_OLD = """static void publish_scope(Live* L, const ScopeTrace* t) {
    const uint32_t ch = L->channels;
    const uint64_t K = L->in->hdr->largest_write_frames;
    LossyCopy c = ring_copy_lossy(&L->in->ring, t->first_index, t->frames, K, L->trace);
    if (c.frames == 0 || c.first_index != t->first_index) {
        // The trace's start was overwritten before it could be copied; in Single mode re-arm so the scope never stays
        // silently stopped without publishing a trace.
        if (L->scope.cfg.mode == TRIG_SINGLE && L->scope.stopped) scope_arm(&L->scope);
        return;
    }
    const uint64_t frames = c.frames;
    ResultBuffer* b = results_begin(L->res, L->scope_slot);"""

PUBLISH_NEW = """// The average's state as the scope's results carry it at byte 152 (ScopeResultInfo; plan Section 52).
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
// beyond max_points. first_index and the trigger time are those of the trace, or of the average's newest record.
static void publish_scope_values(Live* L, const float* tr, uint64_t frames, uint64_t first_index, double trigger_time,
                                 double x0, bool triggered, uint32_t extra_flags) {
    const uint32_t ch = L->channels;
    ResultBuffer* b = results_begin(L->res, L->scope_slot);"""

PUBLISH_TAIL_OLD = """    if (t->triggered) flags |= RESF_TRIGGERED;
    if (L->filtered_active) flags |= RESF_FILTERED;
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
}"""

PUBLISH_TAIL_NEW = """    if (triggered) flags |= RESF_TRIGGERED;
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

static void publish_scope(Live* L, const ScopeTrace* t) {
    const uint64_t K = L->in->hdr->largest_write_frames;
    LossyCopy c = ring_copy_lossy(&L->in->ring, t->first_index, t->frames, K, L->trace);
    if (c.frames == 0 || c.first_index != t->first_index) {
        // The trace's start was overwritten before it could be copied; in Single mode re-arm so the scope never stays
        // silently stopped without publishing a trace.
        if (L->scope.cfg.mode == TRIG_SINGLE && L->scope.stopped) scope_arm(&L->scope);
        return;
    }
    publish_scope_values(L, L->trace, c.frames, t->first_index, t->trigger_time,
                         (static_cast<double>(t->first_index) - t->trigger_time) / L->fs, t->triggered, 0);
}

// The average: the reduced trace in the scope's slot, and, when `full`, the full-rate rows in slot 9.
static void publish_average(Live* L, bool full) {
    const ScopeAverage* a = &L->savg;
    scope_average_frames(a, L->savg_out);
    const double t0 = L->savg_last_trigger - static_cast<double>(a->pre);
    const uint64_t first = t0 > 0.0 ? static_cast<uint64_t>(std::floor(t0)) : 0;
    const double x0 = -static_cast<double>(a->pre) / L->fs;
    publish_scope_values(L, L->savg_out, a->span, first, L->savg_last_trigger, x0, true, RESF_AVERAGED);
    if (!full) return;
    ResultBuffer* b = results_begin(L->res, L->savg_slot);
    float* v = results_values(b);
    const uint32_t ch = L->channels;
    for (uint32_t c = 0; c < ch; ++c)
        for (uint64_t i = 0; i < a->span; ++i) v[c * a->span + i] = L->savg_out[i * ch + c];
    b->kind = RES_SCOPE_AVG;
    b->channels = ch;
    b->points = static_cast<uint32_t>(a->span);
    b->flags = RESF_AVERAGED | RESF_TRIGGERED | (L->filtered_active ? static_cast<uint32_t>(RESF_FILTERED) : 0u);
    b->first_index = first;
    b->end_index = first + a->span;
    b->trigger_time = L->savg_last_trigger;
    b->x0 = x0;
    b->dx = 1.0 / L->fs;
    b->sample_rate = L->fs;
    b->trigger_channel = L->scope_set.scope.trigger.channel;
    b->trace_frames = a->span;
    const ScopeResultInfo info = savg_info(L);
    std::memcpy(b->pad, &info, sizeof(info));
    results_publish(L->res, L->savg_slot, b);
}"""

FUNCS_ANCHOR = "void live_scope_arm(Live* L) { scope_arm(&L->scope); }\n"
FUNCS_NEW = """bool live_savg_init(Live* L, uint32_t slot) {
    const ResultsHeader* h = static_cast<const ResultsHeader*>(L->res);
    if (slot >= h->slot_count || h->slots[slot].kind != RES_SCOPE_AVG || h->slots[slot].max_channels < L->channels ||
        h->slots[slot].max_points < L->max_trace_frames)
        return false;
    if (!scope_average_init(&L->savg, L->channels, L->max_trace_frames)) return false;
    const size_t rec = static_cast<size_t>(L->max_trace_frames + 2 * kAvgHalf) * L->channels;
    L->savg_rec = static_cast<float*>(std::malloc(rec * sizeof(float)));
    L->savg_out = static_cast<float*>(std::malloc(static_cast<size_t>(L->max_trace_frames) * L->channels * sizeof(float)));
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
    if (!scope_average_set(&L->savg, mode, count, span < 2 ? 2 : span, pre)) return false;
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
"""

EDITS = [
    ("#include <vector>\n\n", "#include <vector>\n\n"
     "// the triggered average's helpers, defined with its functions below (plan Section 52)\n"
     "static void savg_restart(Live* L);\nstatic void every_trace_as_needed(Live* L);\n\n"),
    ("    if (L->welch_ready) welch_free(&L->welch);\n    persist_free(&L->persist);\n",
     "    if (L->welch_ready) welch_free(&L->welch);\n    persist_free(&L->persist);\n"
     "    if (L->savg_ready) scope_average_free(&L->savg);\n    std::free(L->savg_rec);\n    std::free(L->savg_out);\n"),
    ("    const bool same_axis = L->scope_on && L->scope.cfg.span == s->scope.span && L->scope.cfg.pre_frames == pre;\n"
     "    L->scope_set = *s;\n"
     "    scope_init(&L->scope, &s->scope);\n"
     "    scope_every_trace(&L->scope, L->persist_on);  // every trace for the persistence, else one trigger at a time\n",
     "    const bool same_axis = L->scope_on && L->scope.cfg.span == s->scope.span && L->scope.cfg.pre_frames == pre;\n"
     "    // the average starts again when what decides its records changes: the trigger, the mode, the span or the\n"
     "    // position (a new pixel count leaves it, plan Section 52)\n"
     "    const bool same_records = L->scope_on && std::memcmp(&L->scope_set.scope, &s->scope, sizeof(s->scope)) == 0;\n"
     "    L->scope_set = *s;\n"
     "    scope_init(&L->scope, &s->scope);\n"
     "    L->scope_on = true;\n"
     "    if (L->savg_ready && scope_average_on(&L->savg) && !same_records) {\n"
     "        scope_average_set(&L->savg, L->savg.mode, L->savg.count, s->scope.span, pre);\n"
     "        savg_restart(L);\n"
     "    }\n"
     "    every_trace_as_needed(L);  // every trace for the persistence or the average, else one trigger at a time\n"),
    ("        scope_every_trace(&L->scope, false);  // one trigger at a time again: traces may overlap\n",
     "        every_trace_as_needed(L);  // one trigger at a time again, unless the average wants every trace\n"),
    ("    L->persist_on = true;\n    scope_every_trace(&L->scope, true);  // every trigger whose trace does not overlap the one before\n",
     "    L->persist_on = true;\n    every_trace_as_needed(L);  // every trigger whose trace does not overlap the one before\n"),
    (PUBLISH_OLD, PUBLISH_NEW),
    (PUBLISH_TAIL_OLD, PUBLISH_TAIL_NEW),
    (FUNCS_ANCHOR, FUNCS_NEW),
    ("    // Start on the first complete sample at or after the interpolated crossing, independent of the scope pretrigger.\n"
     "    L->trig_spec_start = static_cast<uint64_t>(std::ceil(trace.trigger_time));\n",
     "    // Start on the first complete sample at or after the interpolated crossing, independent of the scope pretrigger;\n"
     "    // the vector average rotates the frame back by the fraction between them (plan Section 52).\n"
     "    L->trig_spec_start = static_cast<uint64_t>(std::ceil(trace.trigger_time));\n"
     "    L->trig_spec_shift = static_cast<double>(L->trig_spec_start) - trace.trigger_time;\n"),
    ("                    welch_break(&L->welch);\n                    welch_feed(&L->welch, L->trig_spec_buf, nfft, L->trig_spec_start);\n",
     "                    welch_break(&L->welch);\n                    welch_set_shift(&L->welch, L->trig_spec_shift);\n"
     "                    welch_feed(&L->welch, L->trig_spec_buf, nfft, L->trig_spec_start);\n"),
    ("    WelchConfig c = *cfg;\n    c.channels = L->channels;\n",
     "    WelchConfig c = *cfg;\n    c.channels = L->channels;\n"
     "    if (!triggered) c.vector = false;  // a vector average needs the frames aligned to triggers (plan Section 52)\n"),
    ("    auto take = [&](const ScopeTrace& tr) {\n        if (L->persist_on) persist_trace(L, tr);\n",
     "    auto take = [&](const ScopeTrace& tr) {\n        if (L->persist_on) persist_trace(L, tr);\n"
     "        // the average's triggers wait for the frames of their records (plan Section 52)\n"
     "        if (L->savg_ready && scope_average_on(&L->savg) && tr.triggered) {\n"
     "            if (L->savg_q_count < 64) {\n"
     "                L->savg_queue[(L->savg_q_head + L->savg_q_count) % 64] = tr.trigger_time;\n"
     "                ++L->savg_q_count;\n"
     "            } else {\n"
     "                ++L->savg.skipped;\n"
     "            }\n"
     "        }\n"),
    ("    if (have_last) {\n        publish_scope(L, &last);\n        ++published;\n        queue_triggered_spectrum(L, last);\n    }\n",
     "    const bool averaging = L->savg_ready && scope_average_on(&L->savg);\n"
     "    if (averaging) {  // the records whose frames have arrived: copied, resampled and added\n"
     "        const uint64_t K = L->in->hdr->largest_write_frames;\n"
     "        const uint64_t need = scope_average_record_frames(&L->savg);\n"
     "        while (L->savg_q_count > 0) {\n"
     "            const double tt = L->savg_queue[L->savg_q_head];\n"
     "            const double t0 = tt - static_cast<double>(L->savg.pre);\n"
     "            const uint64_t first = scope_average_first_frame(&L->savg, tt);\n"
     "            if (newest < first + need) break;  // its last frames are still to come\n"
     "            L->savg_q_head = (L->savg_q_head + 1) % 64;\n"
     "            --L->savg_q_count;\n"
     "            const bool too_early = std::floor(t0) < static_cast<double>(kAvgHalf - 1);\n"
     "            const bool broken = L->last_break != UINT64_MAX && L->last_break > first && L->last_break < first + need;\n"
     "            LossyCopy c = {};\n"
     "            if (!too_early && !broken) c = ring_copy_lossy(&L->in->ring, first, need, K, L->savg_rec);\n"
     "            if (too_early || broken || c.frames != need || c.first_index != first) {\n"
     "                if (!L->savg.held && !scope_average_complete(&L->savg)) ++L->savg.skipped;\n"
     "                continue;\n"
     "            }\n"
     "            if (scope_average_add(&L->savg, L->savg_rec, tt)) {\n"
     "                L->savg_dirty = true;\n"
     "                L->savg_last_trigger = tt;\n"
     "            }\n"
     "        }\n"
     "        // Single with a linear count: armed again until the average is complete\n"
     "        if (L->scope.cfg.mode == TRIG_SINGLE && L->scope.stopped && L->savg.mode == SAVG_LINEAR && L->savg.count > 0 &&\n"
     "            !L->savg.held && !scope_average_complete(&L->savg))\n"
     "            scope_arm(&L->scope);\n"
     "    }\n"
     "    if (averaging && L->savg.records > 0) {\n"
     "        // the average in place of the traces, at most 30 times a second of capture (the full rate at most 10)\n"
     "        if (L->savg_force || (L->savg_dirty && newest >= L->savg_next_view)) {\n"
     "            const bool full = L->savg_force || newest >= L->savg_next_full || scope_average_complete(&L->savg);\n"
     "            publish_average(L, full);\n"
     "            ++published;\n"
     "            L->savg_dirty = false;\n"
     "            L->savg_force = false;\n"
     "            L->savg_next_view = newest + static_cast<uint64_t>(L->fs / 30.0);\n"
     "            if (full) L->savg_next_full = newest + static_cast<uint64_t>(L->fs / 10.0);\n"
     "        }\n"
     "        if (have_last) queue_triggered_spectrum(L, last);\n"
     "    } else if (have_last) {\n"
     "        publish_scope(L, &last);\n        ++published;\n        queue_triggered_spectrum(L, last);\n"
     "        L->savg_force = false;\n"
     "    }\n"),
]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    for rel, edits in {"engine/src/live.cpp": EDITS,
                       "engine/src/live.h": [("    uint64_t trig_spec_start;\n",
                                              "    uint64_t trig_spec_start;\n"
                                              "    double trig_spec_shift;    // frames from the trigger to trig_spec_start, 0 to 1\n")]}.items():
        p = root / rel
        raw = p.read_text(encoding="utf-8")
        crlf = "\r\n" in raw
        s = raw.replace("\r\n", "\n")
        done = 0
        for old, new in edits:
            if new in s:
                continue
            if s.count(old) != 1:
                sys.exit(f"{rel}: {s.count(old)} places for {old[:60]!r}; stopped")
            s = s.replace(old, new)
            done += 1
        if rel.endswith("live.cpp"):  # the reduction inside publish_scope_values reads its argument, not L->trace
            i = s.index("static void publish_scope_values(")
            e = s.index("static void publish_scope(Live* L, const ScopeTrace* t) {", i)
            body = s[i:e].replace("L->trace[", "tr[")
            if body != s[i:e]:
                s = s[:i] + body + s[e:]
                done += 1
        if done:
            p.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
        print(f"{rel}: {done} edits")


if __name__ == "__main__":
    main()
