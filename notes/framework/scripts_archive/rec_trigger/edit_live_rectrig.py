"""The recording trigger in the live processing (recording.md, Section 7): live.h's fields and functions (live_rec_trigger_init, live_set_rec_trigger, live_rec_trigger_reconfigure, live_rec_trigger_off), slot 11 among the slot requests (kLiveSlots 12), and live.cpp's feed of each piece and the slot's publication (at a setting, at new triggers and every 50 ms of capture). Argument: the repository root."""
import sys
from pathlib import Path
root = Path(sys.argv[1])

def edit(rel, pairs):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")

edit("engine/src/live.h", [
("""#include "stream_reader.h"
#include "trigger.h"
""",
"""#include "rec_trigger.h"
#include "stream_reader.h"
#include "trigger.h"
"""),
("""    uint64_t savg_next_view;     // capture index from which the averaged trace may be published again
    uint64_t savg_next_full;     // and the full-rate average
};""",
"""    uint64_t savg_next_view;     // capture index from which the averaged trace may be published again
    uint64_t savg_next_full;     // and the full-rate average
    // The recording trigger (rec_trigger.h; recording.md, Section 7): a detector of its own on `in`, the input the
    // scope reads, published in its slot when triggers come and at least every 50 ms of capture.
    bool rectrig_ready;          // the slot exists (live_rec_trigger_init)
    uint32_t rectrig_slot;
    RecTrigger rectrig;
    uint64_t rectrig_pub_count;     // records and triggers at the latest publication
    uint64_t rectrig_pub_triggers;
    uint64_t rectrig_next;       // capture index from which the slot is published again without a new trigger
    bool rectrig_due;            // publish at the next poll (a setting, or switched off)
};"""),
("""// Read, process and publish; returns the number of results published.
uint32_t live_poll(Live* L);
""",
"""// The recording trigger (rec_trigger.h; recording.md, Section 7): live_rec_trigger_init checks the slot (kind
// RES_REC_TRIGGER, room for kRecTrigRecords records); live_set_rec_trigger starts it with a trigger on a channel of
// `in` (false for a channel out of range or no slot), live_rec_trigger_reconfigure gives it a new configuration and
// keeps its records (the generator trigger following its tone), live_rec_trigger_off stops it. Each publishes the slot
// at the next poll.
bool live_rec_trigger_init(Live* L, uint32_t slot);
bool live_set_rec_trigger(Live* L, const TriggerConfig* cfg, uint64_t min_gap, uint64_t generation);
void live_rec_trigger_reconfigure(Live* L, const TriggerConfig* cfg);
void live_rec_trigger_off(Live* L);

// Read, process and publish; returns the number of results published.
uint32_t live_poll(Live* L);
"""),
("""// Results of a capture stream, including the completed FRA run, the input filter, the scope's persistence and the
// harmonics of command 97 (slot 8, written by the command's handler, harmonics_command.h).
constexpr uint32_t kLiveSlots = 11;""",
"""// Results of a capture stream, including the completed FRA run, the input filter, the scope's persistence, the
// harmonics of command 97 (slot 8, written by the command's handler, harmonics_command.h) and the recording trigger.
constexpr uint32_t kLiveSlots = 12;"""),
("""    out[kXyPersistSlot] = {RES_XY_PERSIST, stream_slot, 1, kPersistMaxWidth * kPersistMaxHeight / 4, "xy_persist"};
}""",
"""    out[kXyPersistSlot] = {RES_XY_PERSIST, stream_slot, 1, kPersistMaxWidth * kPersistMaxHeight / 4, "xy_persist"};
    // two 64-bit values (first, last) per record, counted in 32-bit units
    out[kRecTriggerSlot] = {RES_REC_TRIGGER, stream_slot, 1, 4 * kRecTrigRecords, "rec_trigger"};
}"""),
])

edit("engine/src/live.cpp", [
("""static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {""",
"""// ---- the recording trigger (rec_trigger.h; recording.md, Section 7) ----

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
    L->rectrig_next = newest + static_cast<uint64_t>(L->fs / 20.0);
    L->rectrig_due = false;
}

static void queue_triggered_spectrum(Live* L, const ScopeTrace& trace) {"""),
("""        if (L->scope_on) {  // the piece's triggers, then every trace that is ready (scope_feed gives one per call)""",
"""        if (L->rectrig.on)  // the recording trigger, on the same frames as the scope (recording.md, Section 7)
            rec_trig_feed(&L->rectrig, data + L->rectrig.det.cfg.channel, ch, pc->first_index, pc->frames,
                          !pc->after_break);
        if (L->scope_on) {  // the piece's triggers, then every trace that is ready (scope_feed gives one per call)"""),
("""    if (L->scope_on) {  // traces whose post-trigger frames have now arrived, or an auto or free-running trace
        while (scope_feed(&L->scope, nullptr, 1, newest, 0, true, newest, &t)) take(t);
    }""",
"""    if (L->scope_on) {  // traces whose post-trigger frames have now arrived, or an auto or free-running trace
        while (scope_feed(&L->scope, nullptr, 1, newest, 0, true, newest, &t)) take(t);
    }
    // the recording trigger's slot: after a setting, at each new trigger, and at least every 50 ms of capture while on,
    // so that its scanned end keeps up (an armed recorder ends an event only once the end has been scanned)
    if (L->rectrig_ready && (L->rectrig_due || (L->rectrig.on && (L->rectrig.count != L->rectrig_pub_count ||
                                                                  L->rectrig.triggers != L->rectrig_pub_triggers ||
                                                                  newest >= L->rectrig_next)))) {
        publish_rec_trigger(L, newest);
        ++published;
    }"""),
])
print("ok")
