"""Two fixes of the stream readers' contract:
  1. the lock-in stream's writer (engine/src/live.cpp, lockin_piece) publishes at most the stream's largest write K
     at once, in chunks with a block record each, as ring.h requires of every writer;
  2. a break that a gap or silent record makes is carried to the next poll when no data follows it in this one
     (engine/src/block_log.h blocks_pieces, engine/src/stream_reader.h reader_poll, frontend/scm_client/reader.py).
The checks (core_checks.cpp, processing_checks.py) and interfaces.md were edited directly. Run once on the state
before the change; it stops at the first anchor that is not found exactly once.

    python fix_largest_write_and_gap_break.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


patch("engine/src/live.cpp", [
    ('''    if (n > ring_space(&s->ring)) {
        L->lockin_refused += n;
        L->lockin_break_pending = true;
        return;
    }
    BlockRecord rec = {ring_write_count(&s->ring), L->lockin_out[0].index, 0, n,
                       L->lockin_break_pending ? static_cast<uint32_t>(BLK_SESSION_START) : 0u};
    blocks_append(&s->blocks, &rec);
    ring_write(&s->ring, frames.data(), n);
    L->lockin_break_pending = false;
}''', '''    // At most the stream's largest write K at once (ring.h; readers count on it when they decide which frames a write
    // in progress may have overwritten): a batch longer than K, after the processing fell behind, goes in chunks,
    // each with its own block record; only the first carries a break.
    const uint64_t K = s->hdr->largest_write_frames;
    for (uint32_t done = 0; done < n;) {
        const uint32_t m = static_cast<uint32_t>(n - done < K ? n - done : K);
        if (m > ring_space(&s->ring)) {
            L->lockin_refused += n - done;
            L->lockin_break_pending = true;
            return;
        }
        BlockRecord rec = {ring_write_count(&s->ring), L->lockin_out[done].index, 0, m,
                           L->lockin_break_pending ? static_cast<uint32_t>(BLK_SESSION_START) : 0u};
        blocks_append(&s->blocks, &rec);
        ring_write(&s->ring, frames.data() + static_cast<size_t>(done) * ch, m);
        L->lockin_break_pending = false;
        done += m;
    }
}'''),
])

patch("engine/src/block_log.h", [
    ('''// piece as starting after a break (frames were missed before `from`). Writes at most max_pieces pieces and returns
// the index up to which [from, to) was handled: `to`, or less if the pieces ran out, in which case the caller handles
// the rest in its next call.
inline uint64_t blocks_pieces(const BlockRecord* recs, uint64_t n, uint64_t from, uint64_t to, bool initial_break,
                              DataPiece* pieces, uint32_t max_pieces, uint32_t* n_pieces) {
    uint64_t cursor = from;
    bool brk = initial_break;
    uint32_t np = 0;''', '''// piece as starting after a break (frames were missed before `from`). Writes at most max_pieces pieces and returns
// the index up to which [from, to) was handled: `to`, or less if the pieces ran out, in which case the caller handles
// the rest in its next call. *break_owed, if given, says whether a break was found that no piece carries yet (a gap
// or silent record at the end of the range, or an initial break with no data): the caller passes it on as the next
// call's initial_break, so that the first data after a gap that ends a poll still start after a break.
inline uint64_t blocks_pieces(const BlockRecord* recs, uint64_t n, uint64_t from, uint64_t to, bool initial_break,
                              DataPiece* pieces, uint32_t max_pieces, uint32_t* n_pieces, bool* break_owed = nullptr) {
    uint64_t cursor = from;
    bool brk = initial_break;
    uint32_t np = 0;
    if (break_owed) *break_owed = brk;'''),
    ('''        if (a > cursor) {                     // close the piece before the break
            if (np == max_pieces) {
                *n_pieces = np;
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
            return cursor;
        }
        pieces[np++] = {cursor, to - cursor, brk};
        cursor = to;
    }
    *n_pieces = np;
    return cursor;''', '''        if (a > cursor) {                     // close the piece before the break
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
    return cursor;'''),
])

patch("engine/src/stream_reader.h", [
    ('''        handled = blocks_pieces(r->recs, n, c.first_index, end, r->pending_break || !complete, res.pieces,
                                kMaxPieces, &res.n_pieces);
        if (res.n_pieces > 0) r->pending_break = false;''', '''        bool owed = false;  // a break no piece carries yet, such as a gap that ends this poll: the next piece's
        handled = blocks_pieces(r->recs, n, c.first_index, end, r->pending_break || !complete, res.pieces,
                                kMaxPieces, &res.n_pieces, &owed);
        r->pending_break = owed;'''),
])

patch("frontend/scm_client/reader.py", [
    ('''def blocks_pieces(recs, frm, to, initial_break):
    """Split [frm, to) into continuous pieces of data with the block records (oldest first), as block_log.h does."""
    cursor, brk, pieces = frm, initial_break, []''', '''def blocks_pieces(recs, frm, to, initial_break):
    """Split [frm, to) into continuous pieces of data with the block records (oldest first), as block_log.h does."""
    return blocks_pieces_owed(recs, frm, to, initial_break)[0]


def blocks_pieces_owed(recs, frm, to, initial_break):
    """blocks_pieces, and whether a break was found that no piece carries yet (a gap or silent record at the end of
    the range): the reader passes it on to its next poll, as block_log.h's break_owed."""
    cursor, brk, pieces = frm, initial_break, []'''),
    ('''        if zeros:
            cursor = min(e, to)
        brk = True
    if to > cursor:
        pieces.append((cursor, to - cursor, brk))
    return pieces''', '''        if zeros:
            cursor = min(e, to)
        brk = True
    if to > cursor:
        pieces.append((cursor, to - cursor, brk))
        brk = False
    return pieces, brk'''),
    ('''            res.pieces = blocks_pieces(recs, valid, end, self.pending_break or not complete)
            if res.pieces:
                self.pending_break = False''', '''            res.pieces, self.pending_break = blocks_pieces_owed(recs, valid, end, self.pending_break or not complete)'''),
])
print("done")
