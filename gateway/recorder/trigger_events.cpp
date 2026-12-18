// The armed recorder's events (trigger_events.h).
#include "trigger_events.h"

#include <algorithm>
#include <cmath>

static int64_t frame_of(double t) { return static_cast<int64_t>(std::floor(t)); }

static void close_open(TrigJoin* j, std::vector<TrigAction>* out) {
    out->push_back({TRIG_CLOSE, 0.0, 0.0, j->t_first, j->t_last, j->end});
    j->open = false;
    j->newest_k = 0;
}

// The open event takes a record (TRIG_JOIN) or its newest record's later last trigger (TRIG_MOVE): its end follows the
// newest trigger, Eq. (8).
static void take(TrigJoin* j, TrigActionKind kind, double first, double last, std::vector<TrigAction>* out) {
    if (last > j->t_last) {
        j->t_last = last;
        j->end = frame_of(j->t_last) + j->n_post;
    }
    out->push_back({kind, first, last, j->t_first, j->t_last, j->end});
}

void trig_join(TrigJoin* j, uint64_t generation, uint64_t count, const double* pairs, uint32_t n, uint64_t scanned_end,
               std::vector<TrigAction>* out) {
    if (!j->have || generation != j->generation) {  // a new setting: its records are counted from 1 again
        j->have = true;
        j->generation = generation;
        j->seen = 0;
        j->newest_k = 0;
    }
    if (count < j->seen) j->seen = 0;  // (the engine's count never falls within a setting)
    const uint64_t oldest = count >= n ? count - n + 1 : 1;
    if (j->seen + 1 < oldest) j->lost += oldest - (j->seen + 1);
    // the record read last: its last trigger may have moved since
    if (j->open && j->newest_k != 0 && j->newest_k == j->seen && j->seen >= oldest && j->seen <= count &&
        pairs[2 * (j->seen - oldest) + 1] > j->t_last)
        take(j, TRIG_MOVE, pairs[2 * (j->seen - oldest)], pairs[2 * (j->seen - oldest) + 1], out);
    for (uint64_t k = std::max(j->seen + 1, oldest); k <= count; ++k) {
        const double first = pairs[2 * (k - oldest)], last = pairs[2 * (k - oldest) + 1];
        if (j->open && frame_of(first) < j->end) {  // within the event: it goes on
            ++j->bursts;
            j->newest_k = k;
            take(j, TRIG_JOIN, first, last, out);
            continue;
        }
        if (j->open) close_open(j, out);  // a record after the end: the end is final
        if (j->armed && first >= static_cast<double>(j->arm_index)) {
            j->open = true;
            j->t_first = first;
            j->t_last = last;
            j->end = frame_of(last) + j->n_post;
            j->bursts = 1;
            j->newest_k = k;
            ++j->events;
            if (j->once) j->armed = false;
            out->push_back({TRIG_START, first, last, j->t_first, j->t_last, j->end});
        }
    }
    j->seen = count;
    // scanned past the end without a record that joins: the end is final
    if (j->open && static_cast<int64_t>(scanned_end) >= j->end + 1) close_open(j, out);
}

uint64_t trig_seen_at_arming(uint64_t count, const double* pairs, uint32_t n, int64_t arm_index) {
    const uint64_t oldest = count >= n ? count - n + 1 : 1;
    uint64_t seen = oldest - 1;
    for (uint64_t k = oldest; k <= count && pairs[2 * (k - oldest)] < static_cast<double>(arm_index); ++k) seen = k;
    return seen;
}

double trig_progress(const TrigJoin* j, int64_t now) {
    if (!j->open || j->n_post <= 0) return -1.0;
    const double p = static_cast<double>(now - frame_of(j->t_last)) / static_cast<double>(j->n_post);
    return std::clamp(p, 0.0, 1.0);
}
