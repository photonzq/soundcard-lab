// The recording trigger (notes/framework/recording.md, Section 7): a trigger detector of its own on the input the scope
// reads (the filtered input where an input filter is set), apart from the scope's, whose triggers an armed recorder
// reads from the results slot "rec_trigger" (slot 11; results_layout.h, RecTriggerResultInfo) to start and extend its
// events. It takes the scope's trigger kinds (trigger.h: edge, window, pulse width, the generator's phase) and none of
// the scope's mode, holdoff or trace length, so that every trigger counts.
//
// Triggers at the signal's rate are thinned (recording.md, Section 7.9): a trigger starts a new record only when it
// comes at least min_gap frames after the first trigger of the newest record; a trigger that comes sooner is joined
// to the newest record, whose `last` it moves. Each record is thus a burst: the time `first` of its first trigger and
// the time `last` of its last, both fractional input indices, with last - first < min_gap. The gaps between the
// triggers of a burst are shorter than min_gap, so a reader whose post-trigger time is at least min_gap joins the
// records into events exactly as it would join every trigger: record k + 1 continues the event of record k when
// t_first(k + 1) comes before the event's end set by t_last(k). Only the newest record changes (its `last`); once a
// newer record is written, it is final.
//
// The records are kept in a ring of kRecTrigRecords; record number k (counted from 1 since the setting) sits at
// (k - 1) % kRecTrigRecords. A new record starts at most once per min_gap, so a window of length T holds at most
// N(T) = floor(T / min_gap) + 1 record starts (recording.md, Section 7.10, Eq. 11). With min_gap = 10 ms a reader
// that looks every 100 ms (the interval the user allowed, recording.md, Section 7.9) finds at most
// floor(0.1 / 0.01) + 1 = 11 new records, and the 64 records kept span at least 63 x 10 ms = 0.63 s (64 starts need 63
// gaps of at least min_gap), so a reader late by half a second misses none. The recorder in fact reads every 30 ms.
// Both numbers, the 10 ms and the 64, were left to the build by recording.md, Section 7.9, and chosen there
// (Section 7.10) so that a reader looking every 100 ms misses no record.
#pragma once

#include <cstdint>

#include "trigger.h"

constexpr uint32_t kRecTrigRecords = 64;
constexpr double kRecTrigMinGapS = 0.01;  // the default min_gap, 10 ms (recording.md, Section 7.10; see above)

struct RecTrigRecord {
    double first, last;  // fractional input indices of the burst's first and last trigger
};

struct RecTrigger {
    bool on;
    TriggerDetector det;
    uint64_t min_gap;      // frames, at least 1
    uint64_t generation;   // the setting's number (the caller's), 0 before the first setting
    RecTrigRecord rec[kRecTrigRecords];
    uint64_t count;        // records written since the setting
    uint64_t triggers;     // triggers found since the setting, those joined to a record included
    bool started;          // a frame has been scanned since the setting
    uint64_t start_index;  // the first frame scanned since the setting
    uint64_t scanned_end;  // the frames before this index have been scanned
};

// A new setting: the detector with cfg, no records, the generation given.
void rec_trig_set(RecTrigger* t, const TriggerConfig* cfg, uint64_t min_gap, uint64_t generation);
// The same setting with a new detector configuration (the generator trigger's tone reference, which the engine
// follows): the records, the counts and the generation stay.
void rec_trig_reconfigure(RecTrigger* t, const TriggerConfig* cfg);
// No trigger: nothing is scanned; the records stay readable until the next setting.
void rec_trig_off(RecTrigger* t);
// Scan frames first .. first + n - 1 of the trigger channel, x[i * stride]; `follows` is false when they do not follow
// on from the frames scanned before (a break). Returns the triggers found in them.
uint32_t rec_trig_feed(RecTrigger* t, const float* x, uint32_t stride, uint64_t first, uint64_t n, bool follows);
// Record number k (1 .. count), valid while count - k < kRecTrigRecords.
inline const RecTrigRecord& rec_trig_record(const RecTrigger* t, uint64_t k) {
    return t->rec[(k - 1) % kRecTrigRecords];
}
