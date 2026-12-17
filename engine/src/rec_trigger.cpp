#include "rec_trigger.h"

#include <cstring>

void rec_trig_set(RecTrigger* t, const TriggerConfig* cfg, uint64_t min_gap, uint64_t generation) {
    std::memset(t, 0, sizeof(*t));
    trig_init(&t->det, cfg);
    t->min_gap = min_gap > 0 ? min_gap : 1;
    t->generation = generation;
    t->on = true;
}

void rec_trig_reconfigure(RecTrigger* t, const TriggerConfig* cfg) {
    trig_init(&t->det, cfg);  // forgets the previous frame: the next frame arms the detector again
}

void rec_trig_off(RecTrigger* t) { t->on = false; }

static void add(RecTrigger* t, double time) {
    ++t->triggers;
    if (t->count > 0) {
        RecTrigRecord& newest = t->rec[(t->count - 1) % kRecTrigRecords];
        if (time - newest.first < static_cast<double>(t->min_gap)) {
            if (time > newest.last) newest.last = time;
            return;
        }
    }
    t->rec[t->count % kRecTrigRecords] = {time, time};
    ++t->count;
}

uint32_t rec_trig_feed(RecTrigger* t, const float* x, uint32_t stride, uint64_t first, uint64_t n, bool follows) {
    if (!t->on || n == 0) return 0;
    if (!follows) trig_break(&t->det);
    if (!t->started) {
        t->started = true;
        t->start_index = first;
    }
    uint32_t found = 0;
    double out[256];
    uint64_t done = 0;
    while (done < n) {
        uint64_t scanned = 0;
        const uint32_t k = trig_scan(&t->det, x ? x + done * stride : nullptr, stride, first + done, n - done, out,
                                     256, &scanned);
        for (uint32_t i = 0; i < k; ++i) add(t, out[i]);
        found += k;
        if (scanned == 0) scanned = n - done;  // (cannot happen: a full scan stops after a trigger's frame)
        done += scanned;
    }
    t->scanned_end = first + n;
    return found;
}
