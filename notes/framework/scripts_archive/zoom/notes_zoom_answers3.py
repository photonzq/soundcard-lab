"""Plan Section 99.9: the user's last answers on the zoom spectrum (the average shown with the record in progress
beside it; one row per completed record in the window's spectrogram and 3D view; levels also in dBc and dBc/Hz; the
analysis of recordings set aside as a separate project, in the user's words) and the zoom spectrum as decided, one list
for the build. The archive's row. Each edit replaces text that must occur exactly once; nothing is written unless every
edit applies. Run from the repository's root.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

SECTION = r"""
### 99.9 The last answers, and the zoom spectrum as decided

The user answered the rest.

- **The window shows the average with the record in progress beside it.** The average, updated as each record
  completes, is the zoom's trace; the record in progress is drawn lighter on the same axes, with the bar showing its
  fill.
- **One row per completed record** in the window's spectrogram and 3D view: each row an independent record, $T$
  apart.
- **Levels also relative to the centre line**: dBc for lines and dBc/Hz for densities, beside the spectrum's units.
- **No analysis of recordings**: zooming into a recording would be a separate project, in the user's words. The
  generator source shifted into the span is not part of this build either.

**The zoom spectrum as decided**, for the build:

1. **The tap.** The zoom takes the IQ product of Eq. (370) of one demodulator of the lock-in bank, chosen in the zoom
   window, before the demodulator's sections. The bank runs while the zoom does; the demodulator's own output, history
   and log are unchanged.
2. **The decimation.** A chain of equiripple half-band stages of 160 dB (Table 225), each computing only the outputs it
   keeps, skipping its zero taps and adding its symmetric pairs before it multiplies, in double precision. Its outputs
   fall at the capture indices that are multiples of $2^m$, each standing for its index less $\tau$ (Eq. 375). A new
   centre, span or reference, a break in the data or a reopened input resets it, and the outputs of the first $2\tau$
   frames are dropped. Its memory is allocated when the zoom is set (Section 99.4).
3. **Spans and records.** Spans of $\tfrac{25}{32} f_\mathrm{out}$ for $m = 1$ to 20 (Table 223 at 48 kHz); records of
   100 to 12 800 lines ($N$ from 128 to 16 384); the band inside the input's band (Eq. 376).
4. **The record.** A ring of the newest $N$ outputs, and a worker thread that transforms the newest $n$ at the update
   rate, the window over $n$ and the samples padded to $N$, scaled as Eq. (377). RMS averaging over completed records
   only. The results carry the average, the record in progress, $n$, $N$ and the count of records averaged.
5. **The window.** The zoom of one demodulator at a time. Its centre is set in the window: typed, locked to a generator
   tone, following a PLL, or taken from the main page's spectrum cursor, the Lock-in page following. The update rate is
   set in the window, by default 10 Hz while the lines lie more than 1 Hz apart and 3 Hz otherwise, the page working
   the default out. The average is the trace, with the record in progress lighter beside it and a progress bar. A
   spectrogram and a 3D view of its own fold away, one row per completed record. Levels in the spectrum's units and in
   dBc and dBc/Hz.
6. **The checks** of Section 99.4, at 160 dB.
"""

ROW = """| `zoom/notes_zoom_answers3.py` | Plan Section 99.9: the user's last answers (the average with the record in progress beside it, one row per completed record, dBc and dBc/Hz, recordings a separate project) and the zoom spectrum as decided, one list for the build; this row. | Historical |
"""


def edit_plan(s):
    if "### 99.9 The last answers" in s:
        raise SystemExit("already written: nothing changed")
    end = "   The quietest display; nothing new shows for $T$, 5.8 min at $m = 10$ with 12 800 lines.\n"
    if not s.endswith(end):
        raise SystemExit("Section 99.8 is no longer the end of the plan: nothing written")
    return s + SECTION


def edit_readme(s):
    after = next(l for l in s.splitlines(keepends=True) if l.startswith("| `zoom/notes_zoom_answers2.py` |"))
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
