#include "rec_trigger.h"

#include <cstring>

void rec_trig_set(RecTrigger* t, const TriggerConfig* cfg, uint64_t min_gap, uint64_t generation) {
    std::memset(t, 0, sizeof(*t));
    trig_init(&t->det, cfg);
    // min_gap is at least one frame (rec_trigger.h): with 0, two triggers at the same time would make two records.
    t->min_gap = min_gap > 0 ? min_gap : 1;
    t->generation = generation;
    t->on = true;
}

void rec_trig_reconfigure(RecTrigger* t, const TriggerConfig* cfg) {
    trig_init(&t->det, cfg);  // forgets the previous frame: the next frame arms the detector again
}

void rec_trig_off(RecTrigger* t) { t->on = false; }

// One trigger at fractional index `time`, in time order (rec_trigger.h): it starts a new record when it comes at least
// min_gap frames after the first trigger of the newest record, and is otherwise joined to the newest record as its
// last trigger. The gap is measured from the record's first trigger, not its last, so that a record starts at most
// once per min_gap and Eq. 11 of recording.md bounds the records per window; a steady stream of triggers closer than
// min_gap therefore makes a new record every min_gap, each a burst whose internal gaps are all below min_gap.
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
    // The scan stores at most 256 trigger times per call and says how far it got; the loop goes on from there, so the
    // 256 (a design choice; the size of a buffer on the stack) sets only how many scans a
    // piece with many triggers takes, not which triggers are found.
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
