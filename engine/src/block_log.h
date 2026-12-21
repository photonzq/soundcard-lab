// Block records: one 32-byte record per packet (framework plan, Tables 5 and 6), in a ring that the capture thread
// writes and any reader copies without the writer waiting. The same record is used in the recording's block log.
#pragma once

#include <atomic>
#include <cstdint>
#include <cstring>

#include "sample.h"

enum BlockFlags : uint32_t {
    BLK_DISCONTINUITY = 1u << 0,    // driver: AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY
    BLK_SILENT = 1u << 1,           // driver: AUDCLNT_BUFFERFLAGS_SILENT; written as zeros
    BLK_TIMESTAMP_ERROR = 1u << 2,  // driver: AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR
    BLK_GAP = 1u << 3,              // engine: zeros written for missing frames
    BLK_AFTER_REFUSAL = 1u << 4,    // engine: the gap followed a packet refused because the recorder was behind
    BLK_SESSION_START = 1u << 5,    // engine: first record of a session
    BLK_POSITION_CORRECTED = 1u << 6,  // engine: the device position was off by no more than the tolerance and
                                       // was treated as jitter; the packet follows on from the previous one
    BLK_REPEAT_DROPPED = 1u << 7,   // engine: a repeat of the previous packet was dropped (frames = 0)
    BLK_TIME_MISMATCH = 1u << 8,    // engine: a packet whose position advance the clock cannot support was
                                    // dropped (frames = 0); the frames the device lost follow as a gap
    BLK_FILTER_BREAK = 1u << 9,     // filtered stream only: the input filter changed, or settled after a change
                                    // (input_filter.h); readers start again here
};

// Flags after which a reader must not join data across the record's start (phase and averages start again).
constexpr uint32_t kBreakFlags = BLK_DISCONTINUITY | BLK_GAP | BLK_SESSION_START | BLK_SILENT | BLK_FILTER_BREAK;

// Bits 10–12 carry the channel map applied to a stereo capture block. Zero preserves older block records,
// which have no mapping metadata. These bits are independent of the discontinuity flags.
constexpr uint32_t kBlockChannelMapShift = 10;
constexpr uint32_t kBlockChannelMapMask = 7u << kBlockChannelMapShift;

inline uint32_t block_channel_map_flags(uint32_t map) {
    return map < CHMAP_COUNT ? (map + 1) << kBlockChannelMapShift : 0;
}

inline uint32_t block_channel_map(uint32_t flags) {
    const uint32_t code = (flags & kBlockChannelMapMask) >> kBlockChannelMapShift;
    return code > 0 && code <= CHMAP_COUNT ? code - 1 : CHMAP_COUNT;
}

struct BlockRecord {
    uint64_t first_index;      // engine index of the first frame (Eq. 3)
    uint64_t device_position;  // device position returned with the packet
    uint64_t qpc_100ns;        // performance-counter time of the first frame, 100-ns units (0 for a gap record)
    uint32_t frames;           // frames this record covers
    uint32_t flags;            // BlockFlags
};
static_assert(sizeof(BlockRecord) == 32, "the block record is 32 bytes");

// A process-local view of the block ring.
struct BlockRing {
    BlockRecord* recs;
    std::atomic<uint64_t>* count;  // records written so far; lives in the stream header
    uint64_t capacity;             // a power of two
    uint64_t mask;
};

inline bool blocks_view(BlockRing* b, BlockRecord* recs, std::atomic<uint64_t>* count, uint64_t capacity) {
    if (capacity == 0 || (capacity & (capacity - 1)) != 0 || recs == nullptr || count == nullptr) return false;
    b->recs = recs;
    b->count = count;
    b->capacity = capacity;
    b->mask = capacity - 1;
    return true;
}

// The stream's single writer publishes metadata before advancing the sample ring for the same block.
// A record can therefore be visible before all of its frames are available. Use the sample snapshot to bound reads.
inline void blocks_append(BlockRing* b, const BlockRecord* rec) {
    uint64_t c = b->count->load(std::memory_order_relaxed);
    b->recs[c & b->mask] = *rec;
    b->count->store(c + 1, std::memory_order_release);
    std::atomic_thread_fence(std::memory_order_release);  // the next record after this count (race_audit.md, RACE-11)
}

// Reader: copy the newest records, at most max_records, oldest first, keeping only records that cannot have been
// overwritten during the copy (the writer may be writing the record with sequence number equal to the count).
// Returns the number copied; *first_seq is the sequence number of out[0].
inline uint64_t blocks_copy_recent(const BlockRing* b, uint64_t max_records, BlockRecord* out, uint64_t* first_seq) {
    uint64_t c1 = b->count->load(std::memory_order_acquire);
    uint64_t n = c1 < max_records ? c1 : max_records;
    if (n > b->capacity - 1) n = b->capacity - 1;
    uint64_t s = c1 - n;
    for (uint64_t j = 0; j < n; ++j) out[j] = b->recs[(s + j) & b->mask];
    std::atomic_thread_fence(std::memory_order_acquire);
    uint64_t c2 = b->count->load(std::memory_order_relaxed);
    uint64_t oldest = (c2 + 1 > b->capacity) ? c2 + 1 - b->capacity : 0;
    uint64_t drop = oldest > s ? oldest - s : 0;
    if (drop > n) drop = n;
    if (drop > 0) std::memmove(out, out + drop, static_cast<size_t>(n - drop) * sizeof(BlockRecord));
    *first_seq = s + drop;
    return n - drop;
}

// Reader: copy the newest records back to the one that contains index `from`, oldest first, keeping only records that
// cannot have been overwritten. Returns the number copied (at most max_records); *complete is true if the copy reaches
// back to `from`, so that every record overlapping [from, newest) is in out.
inline uint64_t blocks_copy_since(const BlockRing* b, uint64_t from, BlockRecord* out, uint64_t max_records,
                                  bool* complete) {
    uint64_t c1 = b->count->load(std::memory_order_acquire);
    uint64_t limit = c1 < b->capacity - 1 ? c1 : b->capacity - 1;
    if (limit > max_records) limit = max_records;
    uint64_t n = 0;
    bool reached = false;
    while (n < limit) {  // newest first, into out[0], out[1], ...
        out[n] = b->recs[(c1 - 1 - n) & b->mask];
        ++n;
        if (out[n - 1].first_index <= from) {
            reached = true;
            break;
        }
    }
    std::atomic_thread_fence(std::memory_order_acquire);
    uint64_t c2 = b->count->load(std::memory_order_relaxed);
    uint64_t oldest = (c2 + 1 > b->capacity) ? c2 + 1 - b->capacity : 0;  // oldest sequence number still intact
    uint64_t keep = n;
    // The scratch array is still newest first, so discard any overwritten records from its tail before reversing.
    while (keep > 0 && c1 - keep < oldest) {  // out[keep - 1] has sequence number c1 - keep
        --keep;
        reached = false;
    }
    for (uint64_t i = 0; i < keep / 2; ++i) {  // oldest first
        BlockRecord t = out[i];
        out[i] = out[keep - 1 - i];
        out[keep - 1 - i] = t;
    }
    *complete = reached || (c1 == keep);  // all records since the start are present
    return keep;
}

// A stretch of frames that are data and continuous with each other.
struct DataPiece {
    uint64_t first_index;
    uint64_t frames;
    bool after_break;  // the frames do not follow on from the data before this piece
};

// Split [from, to) into continuous pieces of data, using the block records (oldest first) that overlap it. A gap or
// silent record removes its zeros, which are not data, and the data after it start after a break; a discontinuity or
// session start on a packet record starts a new piece at the packet's first frame. initial_break marks the first
// piece as starting after a break (frames were missed before `from`). Writes at most max_pieces pieces and returns
// the index up to which [from, to) was handled: `to`, or less if the pieces ran out, in which case the caller handles
// the rest in its next call. *break_owed, if given, says whether a break was found that no piece carries yet (a gap
// or silent record at the end of the range, or an initial break with no data): the caller passes it on as the next
// call's initial_break, so that the first data after a gap that ends a poll still start after a break.
inline uint64_t blocks_pieces(const BlockRecord* recs, uint64_t n, uint64_t from, uint64_t to, bool initial_break,
                              DataPiece* pieces, uint32_t max_pieces, uint32_t* n_pieces, bool* break_owed = nullptr) {
    uint64_t cursor = from;
    bool brk = initial_break;
    uint32_t np = 0;
    for (uint64_t j = 0; j < n; ++j) {
        const BlockRecord* r = &recs[j];
        if ((r->flags & kBreakFlags) == 0) continue;
        uint64_t a = r->first_index, e = r->first_index + r->frames;
        if (e <= cursor || a >= to) continue;
        bool zeros = (r->flags & (BLK_GAP | BLK_SILENT)) != 0;
        if (!zeros && a < cursor) continue;  // a break before the cursor was handled before it
        if (a > cursor) {                     // close the piece before the break
            if (np == max_pieces) {
                *n_pieces = np;
                if (break_owed) *break_owed = brk;
                return cursor;
            }
            pieces[np++] = {cursor, a - cursor, brk};
            cursor = a;
        }
        if (zeros) cursor = e < to ? e : to;
        brk = true;
    }
    if (to > cursor) {
        if (np == max_pieces) {
            *n_pieces = np;
            if (break_owed) *break_owed = brk;
            return cursor;
        }
        pieces[np++] = {cursor, to - cursor, brk};
        cursor = to;
        brk = false;  // carried by this piece
    }
    *n_pieces = np;
    if (break_owed) *break_owed = brk;
    return cursor;
}

// The moment of a frame (the packets' clock, 100 ns) from the block records, oldest first, that hold or surround it:
// the time stamp of the record that holds the frame, else of the nearer of the last record before it and the first
// after it, moved by the frames between at the nominal rate. Only records of frames with a time stamp count: a gap's
// record has none, and a dropped packet's record (frames 0) carries the stamp that was doubted. 0 when no record counts.
// The engine's console says with it when a drop or a run of zeros happened (engine_main.cpp, events_to_console).
inline uint64_t blocks_time_of(const BlockRecord* recs, uint64_t n, uint64_t index, uint32_t rate) {
    if (rate == 0) return 0;
    const BlockRecord* before = nullptr;
    const BlockRecord* after = nullptr;
    const BlockRecord* holds = nullptr;
    for (uint64_t j = 0; j < n; ++j) {
        const BlockRecord* r = &recs[j];
        if (r->qpc_100ns == 0 || r->frames == 0) continue;
        if (index >= r->first_index && index < r->first_index + r->frames) {
            holds = r;
            break;
        }
        if (r->first_index <= index) before = r;
        else if (after == nullptr) after = r;
    }
    const BlockRecord* use = holds;
    if (use == nullptr) {
        if (before != nullptr && after != nullptr)
            use = index - (before->first_index + before->frames) <= after->first_index - index ? before : after;
        else
            use = before != nullptr ? before : after;
    }
    if (use == nullptr) return 0;
    const double frames = static_cast<double>(static_cast<int64_t>(index - use->first_index));
    const double t = static_cast<double>(use->qpc_100ns) + frames * 1e7 / rate;
    return t > 0.0 ? static_cast<uint64_t>(t + 0.5) : 0;
}
