"""interfaces.md after the two reader fixes: Section 2's reader rules say that every writer publishes at most K frames at
once and that a break with no data after it in a poll carries over to the next; Section 16's lock-in stream says that
a batch longer than K goes in chunks. Run once; it stops at the first anchor that is not found exactly once.

    python edit_docs_largest_write_and_gap_break.py <repository root>
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = P.read_text(encoding="utf-8").replace("\r\n", "\n")


def sub(a, b):
    global s
    assert s.count(a) == 1, (a[:70], s.count(a))
    s = s.replace(a, b)


sub('''   frames from $\\max(s, w_2 + K - C)$ on, with $K$ the largest write and $C$ the capacity from the stream header
   (`ring_copy_lossy` in `ring.h`).
4. Split the copied frames into continuous pieces with the block records (`blocks_pieces` in `block_log.h`) and start
   any averaging or phase-sensitive processing again at each piece marked as following a break.''',
    '''   frames from $\\max(s, w_2 + K - C)$ on, with $K$ the largest write and $C$ the capacity from the stream header
   (`ring_copy_lossy` in `ring.h`). The rule holds because every writer publishes at most $K$ frames at once: a
   writer with more frames writes them in several steps, as the lock-in stream does after the processing fell behind
   (Section 16).
4. Split the copied frames into continuous pieces with the block records (`blocks_pieces` in `block_log.h`) and start
   any averaging or phase-sensitive processing again at each piece marked as following a break. A break that no
   piece of the present read carries, because a gap or a silent packet ends the frames copied, marks the first piece
   of the next read (`blocks_pieces`' `break_owed`, kept by `reader_poll` in `stream_reader.h` and by
   `scm_client/reader.py`).''')
sub('''The first batch
after a break in the capture stream carries `SESSION_START`.''', '''A batch longer than the stream's largest write $K$ (half its
capacity, at least 30 s of outputs), which only a processing stall of that length makes, goes in chunks of at most
$K$ frames, each with its own block record and only the first marked. The first batch
after a break in the capture stream carries `SESSION_START`.''')
P.write_text(s, encoding="utf-8", newline="\n")
print("done")
