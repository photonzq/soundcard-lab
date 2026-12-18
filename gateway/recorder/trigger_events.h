// The armed recorder's events (notes/framework/recording.md, Sections 7.2 and 7.9): the recording trigger's records,
// read from the engine's results slot "rec_trigger" (results_layout.h, RES_REC_TRIGGER; engine/src/rec_trigger.h),
// joined into events. Each record is a burst of triggers, its first and its last trigger time (fractional input
// indices). An event starts at a record that comes while the recorder is armed and no event is open; a later record
// joins it while its first trigger's frame lies before the event's end, floor(t_first) < i_end, and moves the end to
// i_end = floor(t_last) + n_post (Eq. 8). The event closes when a record comes after its end, or when the engine has
// scanned past the end without one: scanned_end >= i_end + 1, since a crossing between frames i_end - 1 and i_end is
// found only once frame i_end is scanned. The newest record's `last` may still move (the engine joins later triggers to
// it), so the record read last is read again at the next reading. Records before the arming, and records while
// disarmed, start no event; Disarm lets an open event go on, its triggers still moving its end (Section 7.9).
#pragma once

#include <cstdint>
#include <vector>

// TRIG_START: a record starts an event; TRIG_JOIN: a new record joins the open event; TRIG_MOVE: the open event's newest
// record has a later last trigger; TRIG_CLOSE: the event's end is final.
enum TrigActionKind { TRIG_START = 0, TRIG_JOIN = 1, TRIG_MOVE = 2, TRIG_CLOSE = 3 };

struct TrigAction {
    TrigActionKind kind;
    double rec_first, rec_last;  // the record (START, JOIN, MOVE)
    double t_first, t_last;      // the event's first and newest trigger
    int64_t end;                 // the event's end, i_end (exclusive input index)
};

struct TrigJoin {
    int64_t n_post = 0;       // frames after the last trigger
    int64_t arm_index = 0;    // records whose first trigger comes before this input index start no event
    bool armed = true;        // new events may start
    bool once = false;        // armed for one event: disarmed once it starts
    // following the slot
    bool have = false;        // a reading has been taken
    uint64_t generation = 0;  // the setting the records come from
    uint64_t seen = 0;        // records taken (the slot's count at the last reading)
    uint64_t lost = 0;        // records that left the slot's ring before they were read
    // the open event
    bool open = false;
    double t_first = 0, t_last = 0;
    int64_t end = 0;
    uint64_t bursts = 0;      // records joined into it
    uint64_t newest_k = 0;    // the number of its newest record (its last may still move), 0 for none
    uint64_t events = 0;      // events started
};

// One reading of the slot: the setting's generation, the records written (count), the newest n of them as pairs
// (first, last), oldest first, and the scanned end. Appends what happened, in order.
void trig_join(TrigJoin* j, uint64_t generation, uint64_t count, const double* pairs, uint32_t n, uint64_t scanned_end,
               std::vector<TrigAction>* out);
// The records to take as seen at the arming, from the first reading of the slot (as trig_join's arguments): those
// whose first trigger comes before arm_index. The engine may have found a trigger after the arming index and
// published it before this reading; taking the slot's whole count as seen would let it start no event (race_audit.md,
// RACE-6). Records come in the order of their first triggers, so this is the number of the last record before
// arm_index, or the one before the slot's oldest record when none is (records that left the slot before the first
// reading are then counted lost by trig_join, as they may have come after the arming).
uint64_t trig_seen_at_arming(uint64_t count, const double* pairs, uint32_t n, int64_t arm_index);
// The progress bar's value (Eq. 10) at newest frame `now` (the frames before it written): (now - floor(t_last)) / n_post,
// clipped to 0 .. 1; -1 when no event is open.
double trig_progress(const TrigJoin* j, int64_t now);
