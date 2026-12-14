"""Adds plan Section 74.5 (what the two-hour lock-in record of Section 67 did differently from the slip test: the
record's metadata, the builds of that afternoon, and the order in which the engine starts the two streams at its start
and on a page's reopen) at the end of Section 74, and its archive row.

    python notes_slip_2h_path.py REPO_ROOT

The anchor must occur exactly once; the script stops without writing anything otherwise."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
archive = root / "notes/framework/scripts_archive/README.md"

ANCHOR = r"""  slips per opening; the 43 lattice points an opening passes give a probability of a slip per point of about
  $56 / (58 \times 43) = 0.022$ on average.
"""

SECTION = r"""
### 74.5 The two-hour record opened its streams from the pages, where the capture starts before the playback opens

At the rate of Section 74.1 the 7735 s of Section 67's record would have held about 15 slips, and it held none, so
that run differed from the slip test's openings in something the device sees. What the record and the Linux computer
still show narrows it down.

The record's own header gives the capture index's rate as 192 000 Hz and counts its time from the capture stream's
start, so the first frame, at 237.6 s, came about four minutes after the capture started, and the stream ran at
192 kHz. A shared-mode run of the engine on the same computer on 12 December took 48 kHz from PipeWire, so the record's
streams were most likely exclusive, as Section 67.1 states. Which engine build served the run is not recorded. That
afternoon the computer held two: the build that `start.sh` starts, rebuilt at 19:28 from e9a83136 without a record of
what it was before, and a separate build, made at 14:47 from the source as of 14:44 by the session that ran the
gain-stability check of Section 24.6, as the build's folder is named. The computer's shell history shows `start.sh`
started without device options shortly before the first slip tests, so the E2x2 and its rate were most likely chosen
on the main page; neither the start time nor the device choices were logged.

The two ways of opening the E2x2 start its streams in different orders (`engine/apps/engine_main.cpp`):

- When the engine starts with both devices named, as the slip test starts it, it opens and configures the capture and
  the playback PCMs first (`input_open`, `render_open`) and then starts both, the capture's thread first and the
  playback's right after (`input_start`, `render_start`).
- When a page chooses a rate on a card that both directions use (codes 60 and 64 with a rate), the engine closes the
  playback, reopens the capture and starts it, and only then opens the playback PCM, which sets up its USB interface,
  and starts it (`reopen_pair`). The capture is already streaming while the playback's interface is set up.

Under implicit feedback the OUT stream advances only as capture transfers come back (Section 72.5), so how far the
playback starts ahead of the device can depend on whether the capture already runs when the playback starts. This is
the one difference in what the device sees that the code shows between the two paths; whether it matters is not
measured. The record also differed in the host's load, since the lock-in and the pages' processing ran in the engine,
and in its analog setup: its inputs 1 and 2 read the tone at $-20.7$ and $-21.0$ dBFS, nearly equal, while the slip
test's 58 openings all read $-15.3$ and $-33.5$ dBFS (their results' `median_dbfs`, both peak levels), so the
cabling, the outputs that played the tone or the input gains were not those of Section 65.1 and of the slip test.

Two observations would tell whether the opening path decides, and which to make is the user's choice:

- A run like the record, started with `start.sh` and the E2x2 chosen at 192 kHz on the main page, with the lock-in on
  inputs 1 and 2 and its history saved from the start of the stream. At the rate from 20 s on of Section 74.1,
  0.0020 per s, an hour holds $0.0020 \times 3600 = 7.2$ slips on average, and none has the chance
  $e^{-7.2} = 7 \times 10^{-4}$; each would show as a step of $-90^\circ$ in the lock-in's phase (Eq. 252).
- The slip test with an option to open the E2x2 as the pages do, with the engine started on the capture alone and the
  playback opened through command 64, repeated over many openings, would show whether the lattice and the rate change
  with the opening path alone, without the lock-in's load.
"""

ROW = ("| `e2x2_rate/notes_slip_2h_path.py` | Adds plan Section 74.5: what the two-hour lock-in record of Section 67 did "
       "differently from the slip test (its metadata, the builds of that afternoon, the order in which the engine starts "
       "the capture and the playback at its start and on a page's reopen) and the two observations that would tell "
       "whether the opening path decides. Argument: the repository's root. | Historical |\n")


def main():
    p = plan.read_text(encoding="utf-8")
    a = archive.read_text(encoding="utf-8")
    if "### 74.5 " in p:
        sys.exit("Section 74.5 is already there")
    if p.count(ANCHOR) != 1:
        sys.exit(f"anchor found {p.count(ANCHOR)} times")
    row_anchor = "| `e2x2_rate/notes_slip_lattice.py` |"
    if a.count(row_anchor) != 1:
        sys.exit("archive anchor not found once")
    i = p.index(ANCHOR) + len(ANCHOR)
    p = p[:i] + SECTION + p[i:]
    j = a.index("\n", a.index(row_anchor)) + 1
    plan.write_text(p, encoding="utf-8", newline="\n")
    archive.write_text(a[:j] + ROW + a[j:], encoding="utf-8", newline="\n")
    print("Section 74.5 added; archive row added")


if __name__ == "__main__":
    main()
