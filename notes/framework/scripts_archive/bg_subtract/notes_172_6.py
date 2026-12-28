"""The background subtraction as built (plan Section 172.6, interfaces.md Section 9.16, the frontend README's paragraph
and its two checks, and this folder's rows in the archive index): each file must equal HEAD's (LF line ends, no NUL
byte) before it is edited, and each insertion's anchor must occur once.

usage: python -I notes_172_6.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
README = "frontend/README.md"
INDEX = "notes/framework/scripts_archive/README.md"

PLAN_TEXT = r"""### 172.6 The subtraction as built, and why the spectrogram's runs before WebGL draws it

The subtraction is built as Sections 172.3 and 172.5 set it out, the user's cases M1, T1 and T3 with the noise
correction C2, W1 and B2. `frontend/web/bgsub.js` holds the background's measurement, the mean and the median, the
median's correction and the subtraction, with no DOM, so that a Node check runs it as it is; `app.js` runs the switch
Bkg and the gear in each of the two headings, the dialog "Background", the Bottom entry and the readers of what is
drawn; `header.js` keeps no entry marked `data-transient` across reloads; interfaces.md, Section 9.16, states the
page's behaviour. The pieces, with what each does:

- *The spectrum.* The frame as received is kept as `specRaw`, a measurement under way takes it, and `specFrame`, which
  the drawing, the octave bands, the band power and the cursor read, is the frame less the background (Eq. (568) on
  its dB levels, the floor of $-300$ dBFS where nothing positive is left). The cross-spectrum's row is subtracted with
  its own background row, and its median is taken without a correction, since its statistics are not those of one
  channel's noise.
- *The spectrogram.* A kept row's codes as drawn come from `sgRowCodes`, which `sgPaintRow` (2D) and `sgReduce`
  (WebGL's texture) both call, and one bin's from `sgCodeAt`, which the cursor and the slices call; the 3D window's
  rows stay raw.
- *The median's correction.* For the spectrum the frames' equivalent count comes with the readout
  (`equivalent_segments`): 1 for the latest segment and for a vector average, whose noise power scatters as one
  segment's, the count for a linear or exponential average, none for peak hold. A spectrogram row is one segment, or
  the power mean of the segments the gateway combines into it, counted from the row interval and the hop without
  their overlap; a peak-held row is not corrected. The median keeps at most 256 frames and $2^{24}$ codes; beyond
  them every second frame kept is dropped and the stride doubles.
- *Bottom.* The entry carries the value with a decimal, "−124.0", so that it never equals one of the list's own, sits
  in the list's rising order, reads "−124 dBFS (background)", and is chosen with the list's own change event; the
  headings' Bottom steppers now read the list as it is at each step.
- *The picture.* A picture of the plot gives "background subtracted (mean of 1.0 s, measured at 22:14:03)" on its
  Shown line, which the user asked for while the build was under way.

*Why the spectrogram's subtraction runs before WebGL draws it.* The user asked whether it is done by WebGL and whether
that would be faster. It is done on the processor for both drawings, because the texture WebGL draws from holds a row
already reduced to the plot's pixel columns, each the largest level of the bins under it (Section 156.9), and the
largest of the levels less each bin's background is not the largest level less one background: a subtraction in the
shader would be exact only where a column holds a single bin. Doing it there would need a texture of every bin, with
the reduction moved into the shader, larger than WebGL's texture limit at the largest FFT lengths (16 385 bins against
a limit of 16 384 on many graphics processors). On the processor the cost was measured in Node
(`scripts_archive/bg_subtract/bench_subtract_codes.js`): a power and a logarithm per bin took 28 µs a row of 1025 bins,
2.6 ms for each second of the default 93.75 rows a second, and 1.4 s for a history of 2000 rows of 16 385 bins, painted
again whole when the switch changes and, in 2D, at each change of Top, Bottom or the colour map. Since the rows are
codes of 0.01 dB, the level less the background depends on the difference of the two codes alone,
$q + 1000\log_{10}(1 - 10^{-d/1000})$ with $d = q - q_b$, which a table of 65 536 entries gives, made once at the
subtraction's first use: 4.7 µs a row of 1025 bins and 0.11 s for the largest history, 6 to 15 times less (the times
vary by some tens of percent from run to run). It differs from the exact result by at most 1 code where the
level stands 3 dB or more above the background (`bgsub_check.js`), and by up to 105 codes closer to it, where the
result lies within the residue's scatter (Section 172.1). WebGL would therefore not be faster by anything that shows.

*Without the subtraction the page takes no logarithm.* The user asked whether the table serves the levels without a
subtraction too. It does not need to: the spectrum's levels come as dB from the engine, which writes $10\log_{10}(2P)$
for each bin (`engine/src/live.cpp`), and the spectrogram's from the gateway, which takes the logarithm of each row's
power (`gateway/src/processing.cpp`) and codes it in 0.01 dB (`bin_append_centi_db`, Section 162); the page maps the
codes to colours by its table of every code's colour (Section 162.7) or in WebGL's shader. The subtraction's table is
used only while a background is subtracted.

*The checks.* `frontend/checks/bgsub_check.js` (31 checks): the mean and the median from known frames, the
correction against `scipy.stats.chi2.median`, the subtraction on levels and on codes, the table against the exact
result, the percentile, the median's store over 2001 frames of simulated noise (the corrected median within 0.03 dB of
the noise's mean, the uncorrected one 1.56 dB low), and the residue's scatter of Eq. (569) on simulated noise, 1.041
against $\sqrt{1 + 1/11} = 1.0445$. `frontend/checks/bg_subtract_check.py` (32 checks) in a headless Edge with the
pages served alone: the spectrogram in 2D and by WebGL, a background measured from 0.5 s of rows, the switch pressed,
99.94 % of the plot area at the colour map's lowest colour where the rows equal the background, a tone 10 dB above it
reading −61.92 dBFS against −61.921 by Eq. (568), Bottom's entry at −124 dBFS (the 5th percentile of the stand-in
slope), not stored across reloads, the picture's Shown line, the switch released giving −140 back; the dialog; the
spectrum, a tone 5.6 dB above the background reading −111.402 dBFS as Eq. (568) gives, Bottom's entry, the picture's
line. The 35 Node checks, `sgram_gl_render_check.py`, `zoom_render_check.py` and `capture_check.py` passed too. Not
tried with an engine and a sound card.
"""

IFACE_TEXT = r"""### 9.16 The background subtracted from the spectrum and the spectrogram

The main page's spectrum and spectrogram each have, beside Bottom in their heading, a switch Bkg (a button with
`aria-pressed`) and a gear (U+E713) that opens the dialog "Background", not modal, for that plot (framework_plan.md,
Section 172):

- *The dialog.* Average, Mean or Median; Length (s), 0.1 to 600, 1 by default; Measure, Clear, Close; a line of three
  lines' room that says what is measured or held ("Mean of 1.0 s, 12 frames, measured at 22:14:03; subtracted.") and
  why the subtraction stopped. Each plot keeps its own average and length, in the hidden lists `spec-bg-type`,
  `spec-bg-seconds`, `sg-bg-type` and `sg-bg-seconds`, kept across reloads; Escape shuts the dialog.
- *Measuring.* Measure averages the frames (the spectrum, timed by their arrival) or rows (the spectrogram, by their
  row interval) that arrive over the length, as they are received: the mean of each bin's power, or its median divided
  by the median-to-mean ratio of noise for the frames' own count (Section 172.5); the background is held with the FFT
  length, the window, the bin width and, for the spectrogram, the channel it was measured with, for as long as the
  page lives.
- *The switch.* Pressed, it subtracts the background held, or measures one first where none matches the plot's
  settings; another FFT length, window, bin width or channel releases it and says so. Released, it draws the raw levels
  again. The subtraction is in full-scale power, bin by bin, before the units, the calibration offsets and the density
  view; where nothing positive is left the spectrum's level is $-300$ dBFS and the spectrogram's code $-32768$, drawn at
  the bottom.
- *Bottom.* While the subtraction is on, Bottom has an entry of its own at the level below which 5 % of the
  background's bins over the frequency axis lie, 0 Hz left out, the lowest of the channels shown, rounded down to
  1 dB: its value carries a decimal ("−124.0"), it reads "−124 dBFS (background)", and it is chosen; released, the
  entry goes and the entry chosen before comes back if the background's was still chosen. An entry marked
  `data-transient` is not kept across reloads by `header.js`.
- *What follows it.* The plots as drawn, the cursors' readouts, the octave bands, the band power and the spectrogram's
  slices; a picture of the plot names it on its Shown line ("background subtracted (mean of 1.0 s, measured at
  22:14:03)"). Save CSV, the Measurements panel, the 3D waterfall window and the zoom window keep the raw levels.

"""

README_TEXT = r"""**Background subtraction.** **Bkg** in the heading of the spectrum and of the spectrogram subtracts a background from
the plot, bin by bin in power; the gear beside it opens **Background**, which sets the average (mean or median) and its
length (1 s by default) and has **Measure** and **Clear**. Turning Bkg on measures a background first when none
matches the plot's FFT length, window and channel. While it is on, Bottom moves to the background's own floor (the
level below which 5 % of its bins lie). It removes steady lines such as hum and the mean noise floor, not the noise's
scatter: average the spectrum to see below the background. Save CSV, Measurements and the 3D and zoom windows keep
the raw levels; a picture of the plot says that the background was subtracted (`notes/framework/interfaces.md`,
Section 9.16).

"""

CHECKS_TEXT = r"""```powershell
node frontend\checks\bgsub_check.js
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\bg_subtract_check.py
```

check the background subtracted from the spectrum and the spectrogram (interfaces note, Section 9.16; framework plan,
Section 172). The first runs `web/bgsub.js` in Node: the mean and the median of a background, the median's
correction, the subtraction on levels and on the rows' codes and its table against the exact result, the percentile,
and on simulated noise the median's store and the residue's scatter of Eq. (569). The second serves the pages without
an engine or a gateway and drives the main page in a headless Edge: the spectrogram in 2D and by WebGL and the
spectrum, each with a background measured from stand-in rows or frames, the switch, the levels drawn, Bottom's entry,
the dialog and the picture's line.

"""

ROWS = [
    "| `bg_subtract/notes_172_6.py` | Section 172.6, interfaces.md Section 9.16, the frontend README's paragraph and its "
    "two checks, and these rows. Argument: the repository's root. | Historical |",
    "| `bg_subtract/bench_subtract_codes.js` | Section 172.6: the spectrogram's subtraction timed in Node, a row of "
    "1025, 4097 and 16 385 bins, 2000 rows each. Argument: `table` (bgsub.js as built) or `exact` (a power and a "
    "logarithm per bin, as first written). | Measured |",
    "| `bg_subtract/commit_s172_6.py` | The subtraction's code, checks and notes committed through a private index "
    "read from HEAD, each edited file taken only if it is HEAD's text with its edits. | Historical |",
]


def text_of(root, path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (Drive's stale copy); read again later")
    work = raw.decode("utf-8").replace("\r\n", "\n")
    head = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", f"HEAD:{path}"],
                          capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    if work != head:
        raise SystemExit(f"{path} differs from HEAD's: another session's edit; nothing written")
    return head


def insert_before(text, anchor, new):
    if text.count(anchor) != 1:
        raise SystemExit(f"{text.count(anchor)} matches for {anchor[:60]!r}")
    return text.replace(anchor, new + anchor, 1)


def main():
    root = Path(sys.argv[1])
    plan, iface, readme, index = (text_of(root, p) for p in (PLAN, IFACE, README, INDEX))
    if not plan[plan.rfind("\n## "):].startswith("\n## 172. ") or "\n### 172.6 " in plan:
        raise SystemExit("the plan does not end with Section 172, or already has 172.6")
    plan = plan.rstrip("\n") + "\n\n" + PLAN_TEXT.rstrip("\n") + "\n"
    iface = insert_before(iface, "## 10. Results computed by the engine: the results mapping", IFACE_TEXT)
    readme = insert_before(readme, "## What runs where", README_TEXT)
    readme = insert_before(readme, "```powershell\n& \"C:\\ProgramData\\anaconda3\\python.exe\" "
                                   "frontend\\checks\\spectrum_margin_render_check.py", CHECKS_TEXT)
    lines = index.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `bg_subtract/edit_plan_172_5.py` |")]
    if len(at) != 1:
        raise SystemExit("not one row of edit_plan_172_5.py in the index")
    lines[at[0] + 1:at[0] + 1] = ROWS
    for path, text in ((PLAN, plan), (IFACE, iface), (README, readme), (INDEX, "\n".join(lines))):
        (root / path).write_bytes(text.encode("utf-8"))
        print("written", path)


main()
