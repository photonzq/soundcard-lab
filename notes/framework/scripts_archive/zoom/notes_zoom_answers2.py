"""Plan Section 99.8: the user's answers to the first four questions still open in Section 99.7 (160 dB; up to 12 800
lines; an update rate set in the window, its default 10 Hz while the lines are more than 1 Hz apart and 3 Hz at 1 Hz
and below, worked out by the page; RMS averaging over whole records only), what follows from them, and the question
they raise (what the window shows while a record fills between averages), with its cases. The archive's row. Each
edit replaces text that must occur exactly once; nothing is written unless every edit applies. Run from the
repository's root.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION = r"""
### 99.8 More answers: 160 dB, up to 12 800 lines, an update rate set in the window, RMS over whole records

The user answered the first four questions of Section 99.7.

- **160 dB** (Table 225). The last stage has 95 taps and 25 multiplies per real output, and the chain takes 8.21
  multiplies per input sample at $m = 10$. Its delay is 29.1 output periods and its settling 58: 0.62 s and 1.24 s at
  $m = 10$. The strongest component outside the span whose residue stays under one line's floor rises by 20 dB
  (Table 226): $-8$ dBFS at $m = 10$ with Hann, $-38$ dBFS at $m = 20$.
- **Up to 12 800 lines**, $N$ from 128 to 16 384. A record of 12 800 lines takes eight times as long as one of 1600 at
  the same span (Table 223): $16\,384/46.875 = 349.5$ s, 5.8 min, at $m = 10$, and 99.4 h at $m = 20$.
- **An update rate set in the window**, by default 10 Hz while the lines lie more than 1 Hz apart and 3 Hz at 1 Hz and
  below, the resolution being taken as the spacing of the lines, $f_\mathrm{out}/N$. The page works out the default
  from the span and the lines and sends the rate; a rate the user sets stays until they change it.
- **RMS averaging over whole records.** Only completed records enter the average, one every $T$, so that the records
  averaged do not overlap and the count says how many independent records it holds. The updates between two completed
  records show the record still filling (Eq. 377).

**What the window shows while it averages, a question these answers raise.** With averaging on, a completed record
joins the average every $T$, and between two of them the worker's updates show a record that is filling. Three ways to
show both:

1. *The average, with the record in progress beside it*: the average drawn as the zoom's trace, updated each time a
   record completes, and the record in progress drawn lighter on the same axes, with the bar showing its fill. Both
   are in view; the lighter trace is broader until its record completes.
2. *The record in progress until it completes, then the average*: the trace is the record filling, replaced by the
   new average when it completes. One trace at a time, but the display changes its nature every $T$.
3. *The average alone*: the trace changes only when a record completes, and the bar shows the next record's fill.
   The quietest display; nothing new shows for $T$, 5.8 min at $m = 10$ with 12 800 lines.
"""

ROW = """| `zoom/notes_zoom_answers2.py` | Plan Section 99.8: the user's answers (160 dB, up to 12 800 lines, the update rate set in the window with its default by spacing, RMS over whole records), what follows, and the question of what the window shows while it averages; this row. | Historical |
"""


def edit_plan(s):
    if "### 99.8 More answers" in s:
        raise SystemExit("already written: nothing changed")
    end = "7. **Later or now**: a zoom of a recording, and a generator source shifted into the span.\n"
    if not s.endswith(end):
        raise SystemExit("Section 99.7 is no longer the end of the plan: nothing written")
    return s + SECTION


def edit_readme(s):
    after = next(l for l in s.splitlines(keepends=True) if l.startswith("| `zoom/notes_zoom_answers.py` |"))
    return s.replace(after, after + ROW)


def main():
    out = []
    for path, fn in ((PLAN, edit_plan), (README, edit_readme)):
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = fn(raw.replace("\r\n", "\n"))
        out.append((path, text.replace("\n", "\r\n") if crlf else text))
    for path, text in out:
        path.write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
