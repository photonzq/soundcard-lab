// A reader of a stream mapping that the writer does not wait for (framework plan, Section 5 and Eq. 7): each call
// returns the new frames since the previous call, how many were missed, and the continuous pieces of data among them
// according to the block records, so that a consumer starts its averaging or phase-sensitive processing again exactly
// at each break and loses no valid frame. The FFT demo uses it in-process; the Python reader follows the same steps
// on the same mapping.
#pragma once

#include <cstdint>
#include <cstdlib>

#include "block_log.h"
#include "ring.h"
#include "shm_layout.h"

constexpr uint32_t kMaxPieces = 32;

struct StreamReader {
    StreamViews* v;
    uint64_t next_index;  // index expected at the next call
    bool started;
    sample_t* buf;  // buf_frames frames
    uint64_t buf_frames;
    BlockRecord* recs;  // scratch for block records
    uint64_t recs_cap;
    uint64_t missed_total;
    bool pending_break;  // a break since the last piece that has yet to be reported
};

struct ReadResult {
    uint64_t first_index;  // index of buf[0]
    uint64_t frames;       // frames in buf (pieces cover them except the zeros of gaps)
    uint64_t missed;       // frames lost since the previous call (overwritten before they could be copied)
    uint32_t n_pieces;
    DataPiece pieces[kMaxPieces];  // piece data at buf + (piece.first_index - first_index) * channels
};

inline bool reader_init(StreamReader* r, StreamViews* v, uint64_t buf_frames) {
    r->v = v;
    r->next_index = 0;
    r->started = false;
    r->buf_frames = buf_frames;
    r->buf = static_cast<sample_t*>(std::malloc(static_cast<size_t>(buf_frames * v->ring.channels) * sizeof(sample_t)));
    r->recs_cap = v->blocks.capacity;
    r->recs = static_cast<BlockRecord*>(std::malloc(static_cast<size_t>(r->recs_cap) * sizeof(BlockRecord)));
    r->missed_total = 0;
    r->pending_break = false;
    return r->buf != nullptr && r->recs != nullptr;
}

inline void reader_free(StreamReader* r) {
    std::free(r->buf);
    std::free(r->recs);
    r->buf = nullptr;
    r->recs = nullptr;
}

// Start reading at `index` (for example 0, to read a stream from its beginning while it is still in the ring).
inline void reader_start_at(StreamReader* r, uint64_t index) {
    r->next_index = index;
    r->started = true;
}

// Copy the frames written since the previous call (at most buf_frames; the oldest first if more are waiting). The
// first call, unless reader_start_at was used, starts at the current write count and returns nothing.
inline ReadResult reader_poll(StreamReader* r) {
    ReadResult res;
    res.first_index = 0;
    res.frames = 0;
    res.missed = 0;
    res.n_pieces = 0;
    const uint64_t K = r->v->hdr->largest_write_frames;
    if (!r->started) {
        reader_start_at(r, r->v->ring.counts->write_count.load(std::memory_order_acquire));
        res.first_index = r->next_index;
        return res;
    }
    LossyCopy c = ring_copy_lossy(&r->v->ring, r->next_index, r->buf_frames, K, r->buf);
    res.first_index = c.first_index;
    res.frames = c.frames;
    res.missed = c.missed;
    r->missed_total += c.missed;
    if (c.missed > 0) r->pending_break = true;
    uint64_t end = c.first_index + c.frames;
    uint64_t handled = end;
    if (c.frames > 0) {
        bool complete = false;
        uint64_t n = blocks_copy_since(&r->v->blocks, c.first_index, r->recs, r->recs_cap, &complete);
        // The sample copy and block-record copy have independent retention windows. If the block history is
        // incomplete, still return the copied samples and mark the first piece as a break.
        const bool initial_break = r->pending_break || !complete;
        handled = blocks_pieces(r->recs, n, c.first_index, end, initial_break, res.pieces,
                                kMaxPieces, &res.n_pieces, &r->pending_break);
        res.frames = handled - c.first_index;
    }
    // If the piece array filled up, resume from the unhandled index even though more samples were already copied.
    if (c.frames > 0 || c.missed > 0) r->next_index = handled;
    return res;
}
