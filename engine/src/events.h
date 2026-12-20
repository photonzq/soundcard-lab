// Event ring: fixed 64-byte records written by any engine thread, read by any process (framework plan, Section 5).
// A writer reserves its event with one fetch-and-add, claims the event's slot with a compare-and-swap of the slot's
// sequence word to a busy value, writes the record, and then stores the record's own sequence number (its event count
// plus one). No writer waits for another; a reader accepts a record only when its sequence number matches before and
// after the copy.
//
// The claim keeps a second writer out of a slot whose first writer has not finished (framework plan, Section 107): a
// writer stopped inside its record can be overtaken by one a whole ring later, and without the claim the late writer's
// stores would land under the newer record's completed number, which a reader would accept as a whole record. A writer
// that finds its slot busy, or finds a newer event already complete in it, gives its own event up and writes nothing;
// the ring has wrapped by then, so a reader that far behind would miss events anyway. Events given up are not counted.
#pragma once

#include <atomic>
#include <cstdint>
#include <cstring>

enum EventCode : uint32_t {
    EV_NONE = 0,
    EV_SESSION_START = 1,    // arg0: device position of the first packet
    EV_GAP = 2,              // arg0: frames filled with zeros
    EV_REFUSED = 3,          // first packet refused because the lossless reader was behind
    EV_DISCONTINUITY = 4,    // driver flag on a packet whose position followed on
    EV_POSITION_BACK = 5,    // arg0: device position, arg1: frames it went back
    EV_LONG_GAP = 6,         // arg0: frames missing (more than the limit), a new session follows
    EV_TIMESTAMP_ERROR = 7,  // driver flag
    EV_DEVICE_LOST = 8,      // arg0: HRESULT
    EV_STREAM_OPEN = 9,
    EV_STREAM_START = 10,
    EV_STREAM_STOP = 11,
    EV_ERROR = 12,  // arg0: error code
    EV_MARK = 13,
    EV_REPEAT_DROPPED = 14,  // first repeated packet dropped in a session; arg0: device position
    EV_UNDERRUN = 15,        // render: the device ran out of frames; arg0: frames skipped, arg1: play position
    EV_CLIPPED = 16,         // render: first sample held at the level limit in a session
    EV_TIME_MISMATCH = 17,   // capture: a packet dropped because its position and time stamp disagree; arg0: the
                             // disagreement in frames, arg1: its frames
    EV_EFFECTS_CHANGED = 18, // capture: Windows' effects on a shared-mode input changed; arg0: effect bits on,
                             // arg1: of those, the bits the stream may not switch off
    EV_FILTER_CHANGE = 19,   // capture: the input filter changed (input_filter.h); index: where it started, arg0:
                             // the change's generation, arg1: frames until it has settled
    EV_VOLUME_CHANGED = 20,  // capture or render: Windows' endpoint volume or mute changed (interfaces.md Section
                             // 22.1); arg0: mute, arg1: the level in millidecibels as a signed 64-bit integer
    EV_PASS_OFFSET = 21,     // render: the pass-through chose its offset (passthrough.h); index: output index, arg0:
                             // L and arg1: the least offset measured, both in frames as signed 64-bit integers;
                             // text "playing", or "refused" when the latency set is below the least plus the margin
    EV_PASS_MISSING = 22,    // render: the pass-through played missing input frames as silence; index: the first
                             // output index of the run, arg0: frames in this block, arg1: the first input index
    EV_PASS_DRIFT = 23,      // render: the pass-through's headroom moved by more than its margin since the offset was
                             // chosen (two clocks); arg0: the drift in frames (signed), arg1: L
    EV_TIME_REBASE = 24,     // capture: the time rule found its reference off (ingest.h): a packet agreed with the
                             // packet dropped before it, which became the reference; arg0: the packet's mismatch
                             // against the old reference in frames (signed), arg1: stale frames given back
    EV_ZERO_RUN = 25,        // capture: more than kZeroRunFlag consecutive samples exactly zero on one channel after a
                             // non-zero sample (ingest.h; framework_plan.md, Section 77), a suspicion only, the samples
                             // left as they are; index: the run's first frame, arg0: the channel (0-based), arg1: 0 when
                             // the run passes kZeroRunFlag frames, then a second event with its length when it ends
};

struct EventRecord {
    std::atomic<uint64_t> seq;  // event count + 1 once complete; kEventBusy | (event count + 1) while a writer holds
                                // the slot; 0 before its first event
    uint64_t index;             // sample index at the event
    uint64_t qpc_100ns;         // time, 100-ns units (0 if not known)
    uint32_t code;              // EventCode
    uint32_t session;
    uint64_t arg0;
    uint64_t arg1;
    uint32_t stream;  // the engine's stream slot (kMaxStreams for events of the engine as a whole)
    char text[12];    // short text, zero-terminated if shorter
};
static_assert(sizeof(EventRecord) == 64, "the event record is 64 bytes");

struct EventRingHeader {
    uint64_t capacity;  // records, a power of two
    uint64_t mask;
    alignas(64) std::atomic<uint64_t> count;  // events reserved so far
};

// Copy of an event, as a reader sees it.
struct EventData {
    uint64_t number;  // event count of this event
    uint64_t index;
    uint64_t qpc_100ns;
    uint32_t code;
    uint32_t session;
    uint64_t arg0;
    uint64_t arg1;
    uint32_t stream;
    char text[12];
};

struct EventRing {
    EventRingHeader* hdr;
    EventRecord* recs;
};

// The top bit of a slot's sequence word while a writer holds the slot; never part of a complete record's number.
constexpr uint64_t kEventBusy = uint64_t{1} << 63;

// Write one event. Returns false when the event was given up because its slot was busy or already held a newer event
// (see the top of this file); every caller may ignore that.
inline bool event_write(EventRing* e, uint32_t stream, uint32_t code, uint64_t index, uint64_t qpc_100ns,
                        uint32_t session, uint64_t arg0, uint64_t arg1, const char* text) {
    if (e == nullptr || e->hdr == nullptr) return false;
    uint64_t i = e->hdr->count.fetch_add(1, std::memory_order_acq_rel);
    EventRecord* r = &e->recs[i & e->hdr->mask];
    uint64_t cur = r->seq.load(std::memory_order_relaxed);
    do {
        if ((cur & kEventBusy) != 0 || cur >= i + 1) return false;
    } while (!r->seq.compare_exchange_weak(cur, kEventBusy | (i + 1), std::memory_order_acq_rel,
                                           std::memory_order_relaxed));
    std::atomic_thread_fence(std::memory_order_release);
    r->index = index;
    r->qpc_100ns = qpc_100ns;
    r->code = code;
    r->session = session;
    r->arg0 = arg0;
    r->arg1 = arg1;
    r->stream = stream;
    std::memset(r->text, 0, sizeof(r->text));
    if (text != nullptr) {
        size_t n = std::strlen(text);
        std::memcpy(r->text, text, n < sizeof(r->text) ? n : sizeof(r->text));
    }
    r->seq.store(i + 1, std::memory_order_release);
    return true;
}

inline uint64_t event_count(const EventRing* e) { return e->hdr->count.load(std::memory_order_acquire); }

// Copy event number i. Returns false if it is not complete yet or was overwritten.
inline bool event_read(const EventRing* e, uint64_t i, EventData* out) {
    const EventRecord* r = &e->recs[i & e->hdr->mask];
    if (r->seq.load(std::memory_order_acquire) != i + 1) return false;
    out->number = i;
    out->index = r->index;
    out->qpc_100ns = r->qpc_100ns;
    out->code = r->code;
    out->session = r->session;
    out->arg0 = r->arg0;
    out->arg1 = r->arg1;
    out->stream = r->stream;
    std::memcpy(out->text, r->text, sizeof(out->text));
    std::atomic_thread_fence(std::memory_order_acquire);
    return r->seq.load(std::memory_order_relaxed) == i + 1;
}

inline const char* event_name(uint32_t code) {
    switch (code) {
    case EV_SESSION_START: return "session start";
    case EV_GAP: return "gap";
    case EV_REFUSED: return "refused";
    case EV_DISCONTINUITY: return "discontinuity";
    case EV_POSITION_BACK: return "position back";
    case EV_LONG_GAP: return "long gap";
    case EV_TIMESTAMP_ERROR: return "timestamp error";
    case EV_DEVICE_LOST: return "device lost";
    case EV_STREAM_OPEN: return "stream open";
    case EV_STREAM_START: return "stream start";
    case EV_STREAM_STOP: return "stream stop";
    case EV_ERROR: return "error";
    case EV_MARK: return "mark";
    case EV_REPEAT_DROPPED: return "repeat dropped";
    case EV_UNDERRUN: return "underrun";
    case EV_CLIPPED: return "clipped";
    case EV_TIME_MISMATCH: return "time mismatch";
    case EV_EFFECTS_CHANGED: return "effects changed";
    case EV_FILTER_CHANGE: return "filter change";
    case EV_VOLUME_CHANGED: return "volume changed";
    case EV_PASS_OFFSET: return "pass offset";
    case EV_PASS_MISSING: return "pass missing";
    case EV_PASS_DRIFT: return "pass drift";
    case EV_TIME_REBASE: return "time rebase";
    case EV_ZERO_RUN: return "zero run";
    default: return "?";
    }
}
