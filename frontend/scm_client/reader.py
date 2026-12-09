"""A reader of a stream mapping that the engine does not wait for, following engine/src/stream_reader.h: each poll
returns the frames written since the previous poll, the frames missed, and the continuous pieces of data among them
(Eq. 7 of the plan; ring_copy_lossy in ring.h and blocks_pieces in block_log.h)."""
from dataclasses import dataclass, field

import numpy as np

from . import atomics
from . import layout as L


@dataclass
class ReadResult:
    first_index: int = 0
    data: np.ndarray = None  # frames x channels, float32, starting at first_index
    missed: int = 0
    pieces: list = field(default_factory=list)  # (first_index, frames, after_break)


def blocks_pieces(recs, frm, to, initial_break):
    """Split [frm, to) into continuous pieces of data with the block records (oldest first), as block_log.h does."""
    return blocks_pieces_owed(recs, frm, to, initial_break)[0]


def blocks_pieces_owed(recs, frm, to, initial_break):
    """blocks_pieces, and whether a break was found that no piece carries yet (a gap or silent record at the end of
    the range): the reader passes it on to its next poll, as block_log.h's break_owed."""
    cursor, brk, pieces = frm, initial_break, []
    for first, frames, flags in recs:
        if not flags & L.BREAK_FLAGS:
            continue
        a, e = first, first + frames
        if e <= cursor or a >= to:
            continue
        zeros = bool(flags & (L.BLK_GAP | L.BLK_SILENT))
        if not zeros and a < cursor:
            continue
        if a > cursor:
            pieces.append((cursor, a - cursor, brk))
            cursor = a
        if zeros:
            cursor = min(e, to)
        brk = True
    if to > cursor:
        pieces.append((cursor, to - cursor, brk))
        brk = False
    return pieces, brk


def copy_range(s, first, end):
    """Frames first .. end - 1 of a stream mapping (frames x channels), or None if they are not all written yet or some
    may have been overwritten (the validity rule of Eq. 7, checked after the copy)."""
    c, k = s.capacity, s.largest_write
    n = end - first
    if n <= 0 or n > c - k:
        return None
    w1 = s.write_count()
    if end > w1 or first < (w1 + k - c if w1 + k > c else 0):
        return None
    i0 = first % c
    if i0 + n <= c:
        data = s.samples[i0:i0 + n].copy()
    else:
        data = np.concatenate([s.samples[i0:], s.samples[:n - (c - i0)]])
    atomics.fence()
    w2 = s.write_count()
    if first < (w2 + k - c if w2 + k > c else 0):
        return None
    return data


class StreamReader:
    def __init__(self, stream, max_frames):
        self.s = stream
        self.max_frames = max_frames
        self.next = None
        self.pending_break = False
        self.missed_total = 0

    def start_at(self, index):
        self.next = index

    def _copy_frames(self, start, n):
        c = self.s.capacity
        i0 = start % c
        first = min(n, c - i0)
        if first == n:
            return self.s.samples[i0:i0 + n].copy()
        return np.concatenate([self.s.samples[i0:], self.s.samples[:n - first]])

    def _records_since(self, frm):
        """blocks_copy_since of block_log.h: the block records back to the one that contains `frm`, oldest first,
        keeping only records that cannot have been overwritten, and whether every record overlapping [frm, newest) is
        among them."""
        cap = self.s.block_capacity
        c1 = self.s.block_count()
        limit = min(c1, cap - 1)
        idx = (c1 - 1 - np.arange(limit, dtype=np.int64)) & (cap - 1)  # newest first
        recs = self.s.blocks[idx].copy()
        atomics.fence()
        c2 = self.s.block_count()
        oldest = c2 + 1 - cap if c2 + 1 > cap else 0  # oldest sequence number still intact
        hits = np.nonzero(recs["first_index"] <= frm)[0]
        reached = len(hits) > 0
        n = int(hits[0]) + 1 if reached else limit
        keep = max(0, min(n, c1 - oldest))  # recs[j] has sequence number c1 - 1 - j
        if keep < n:
            reached = False
        recs = recs[:keep][::-1]
        complete = reached or c1 == keep
        return [(int(r["first_index"]), int(r["frames"]), int(r["flags"])) for r in recs], complete

    def poll(self):
        res = ReadResult(data=np.zeros((0, self.s.channels), dtype=np.float32))
        if self.next is None:
            self.next = self.s.write_count()
            res.first_index = self.next
            return res
        c, k = self.s.capacity, self.s.largest_write
        w1 = self.s.write_count()
        s = max(self.next, w1 + k - c if w1 + k > c else 0)
        s = min(s, w1)
        end = min(w1, s + self.max_frames)
        data = self._copy_frames(s, end - s) if end > s else res.data
        atomics.fence()
        w2 = self.s.write_count()
        valid = min(max(s, w2 + k - c if w2 + k > c else 0), end)
        data = data[valid - s:]
        res.first_index, res.data = valid, data
        res.missed = valid - self.next if valid > self.next else 0
        self.missed_total += res.missed
        if res.missed:
            self.pending_break = True
        if end > valid:
            recs, complete = self._records_since(valid)
            res.pieces, self.pending_break = blocks_pieces_owed(recs, valid, end, self.pending_break or not complete)
        if end > valid or res.missed:
            self.next = end
        return res
