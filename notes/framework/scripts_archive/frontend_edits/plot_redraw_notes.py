"""performance_review.md: a section on plot areas that stay put and on painting only the plot area (keepAxes): what a
fixed layout saves by itself, the benchmark of keepAxes (keep_axes_bench.py), and the audit of every page's plots for
layout that moves, its findings open for the user's decision; interfaces.md Section 9.9 points to it.
Each old text must occur once; files keep their line ends; a part whose new text is already there is skipped.
Run from the repository root:  python plot_redraw_notes.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"

SECTION = r"""## Plot areas that stay put, and painting only the plot area

The user saw the lock-in's plots "dither" and asked whether making the axes stay would also save drawing. The cause of
the dithering, and its fix, are in interfaces.md, Section 9.9: a plot's margin followed its widest tick label at
every draw, and the plot area moved whenever an automatic range changed the labels' width. This section answers the
question of drawing, with a benchmark, and lists what an audit of every page's plots found besides.

### A fixed layout saves little drawing by itself

Every frame of a plot that streams paints its whole canvas: the background, the grid, the labels and the traces. A
margin that no longer moves does not change that, and the browser's costliest share, the commit of a changed canvas
and its compositing (Section "Where a page's time went"), depends on how often and how large a canvas changes, not on
what is drawn in it. What a moving margin did cost besides were the jobs keyed on the plot area's width, which now run
only after a deliberate change: the Meters trend reduced every trace's values to its pixel columns again at each
change of width (`meters.js`, `drawTrend`, the strokes redone when `P.pw` changes), and the main page's scope sent its
persistence settings again and dropped the picture, since the picture's width is the plot area's (`app.js`,
`sendPersist`).

### Painting only the plot area

With the plot area fixed, the axes need not be painted at every frame. A `Plot` made with `keepAxes` (interfaces.md,
Section 9.9) paints only its plot area at each frame and paints its margins, with the tick labels and the units,
only when what they hold changed. `scripts_archive/perf/keep_axes_bench.py` measured it in a headless Edge with no GPU,
the canvases drawn on the processor as in the checks, with the repository's `plot.js` and no engine or gateway: a plot
of 1200 by 400 pixels with eleven x labels, nine y labels, two units and two traces of 2000 points that move from
frame to frame; after each frame `getImageData` of one pixel makes the browser draw the frame at once, so that the
time holds the drawing and not only the recording of the commands; each time is the median of five rounds of 300
frames.

| Measured | Full repaint | Plot area only (`keepAxes`) |
|---|---|---|
| Pixels differing from a full repaint, of 480 000: after 60 frames with the same axes; after the y labels changed; after a stale line wider than the plot area | | 0, 0, 0 |
| Time per frame with the traces (ms) | 2.30 | 2.20 |
| Time per frame of the axes alone, no traces (ms) | 0.60 | 0.45 |

The first version left 2 pixels in 480 000 different by 3 of 255 grey levels, and a whole column for the one frame in
which the margins were painted again: the grid's last lines lie one pixel outside the plot area, at its right and
bottom edges, and painting the margins erased them for that frame. The plot area's repaint now takes in that band.

The saving is the tick labels' and units' text, $\Delta t = 0.60 - 0.45 = 0.15$ ms a frame of the axes alone, and
$2.30 - 2.20 = 0.10$ ms a frame with the traces. A page saves its plots' draws a second times that:

$$S = n\,\Delta t,$$

where $n$ is the frames a second drawn by the plots made with `keepAxes`. On the main page the scope comes about 26
times a second and the spectrum 11.7 times (Section "What each page receives and draws"), $n \approx 38$, so
$S \approx 38 \times (0.10 \text{ to } 0.15) = 3.8$ to $5.7$ ms a second, the same order as the 4 ms a second the
grid's lines and labels took in the profile of Section "Where a page's time went"; the lock-in's strip chart, drawn
about 23.5 times a second, saves $23.5 \times (0.10 \text{ to } 0.15) = 2.4$ to $3.5$ ms a second, and the Meters trend
at about 25 a second $2.5$ to $3.8$ ms a second. Against a main thread busy about 215 ms a second on the main page
these are 2 to 3 %. The compositor's share should not change, since each frame still changes the canvas. The pages
themselves were not profiled with `frontend/tools/perf_profile.py`: an engine and a gateway were running on this
computer when it was built, and the profiler starts its own.

### What the audit of the plots found besides

An audit of every plot on every page (`app.js`, `generator.js`, `lockin.js`, `fra.js`, `sweeps.js`, `impedance.js`,
`meters.js`, `histogram.js`, `calibration.js`, `filters.js`, `genfilter.js`, `polezero.js`) looked for anything else
that moves a plot or makes it repaint without need. Its findings, checked at their code, are open for the user's
decision; the line numbers are those of main when it was read.

| What moves or repaints | When | Where | Why |
|---|---|---|---|
| Both spectrogram slices change height by a line, and are reallocated and drawn again | The pointer enters or leaves the spectrogram with the slices on | `index.html`, `#sg-slice-info`; `app.js`, `showIn($("sg-slice-info"), ...)` | The line is empty or one line tall, with no room reserved, above the slices that take the rest of the box |
| The x axis, its grid and the y axis rescale at each step | A sweep runs | `sweeps.js`, the home range from the points measured so far (lines 447 to 475) | The planned levels and frequencies are known but not used for the axis |
| The strip chart's y grid, labels and SI prefix change and can flip back | Spot readings stream | `impedance.js`, `linearHome` at each draw (line 1056) | No hysteresis |
| The y axes of the magnitude, phase, delay, SNR and distortion plots rescale at each step | A stepped FRA run | `fra.js`, the ranges from each partial result (lines 1602 to 1652) | The x axis is fixed to the band during a run, the y axes are not |
| The phase-transform correlation's scale flips between two 1-2-5 values | Its peak lies near a step | `app.js`, `ymax = niceAbove(big)` at each frame (line 3428) | No hysteresis |
| The lock-in's strip chart and phasor change height by a line | A PLL locks or unlocks, at a plots width of about 600 to 700 px | `lockin.html`, `#li-pll-read`; `lockin.js`, "locked for … s" or "not locked" (line 1747) | The line wraps only with the longer text; no room reserved |
| The histogram's logarithmic axis jumps by a decade | The largest or smallest count lies near a power of ten | `histogram.js`, `top` and `bottom` at each message (lines 225 to 226) | The linear axis has hysteresis, the logarithmic one has not |
| An automatic range shrinks and grows again at each frame | Frames whose span changes more than threefold (bursts, gaps; the Generator page's silence gives ±FS) | `niceRange` in `plot.js` and `lockin.js`, and its callers | Its rule for shrinking has no delay; with the scope's persistence each flip sends the settings again and drops the picture |
| Every response plot resizes, and a scroll bar may appear | The first partial result of an FRA run shows the coherence, SNR and distortion panels | `fra.js`, the panels shown with their first values (lines 609 to 612) | Panels appear with their data |
| The impulse plot's area moves sideways | A gate is applied or released, Full record, a zoom, a new result | `fra.js`, `fraLabelMargin` without a key (line 958) | The margin follows the labels |
| A canvas is reallocated and drawn again whole with no change of size | Any layout change of a fraction of a pixel | `plot.js` and `lockin.js`, `Plot.resize()` from the ResizeObserver | No check that the canvas's pixel size changed (the Meters page's sparklines have one) |
| A plot shows empty for a frame | Every resize | `impedance.js`, `calibration.js`, `filters.js`, `genfilter.js`: redrawn in the next frame | Not drawn at once, as the other pages do (Section "Where a page's time went") |
| The spectrogram's heading line is laid out again | Every spectrogram draw and pointer move | `app.js`, `#sgram-info` written without checking for a change (line 1064) | Its size does not change, so the cost is the layout alone |
| A neighbouring plot resizes once | The lock-in's statistics table shows, the Impedance spot panel appears, the histogram's statistics table empties, the Generator page's stale note wraps | `lockin.js`, `impedance.js`, `histogram.js`, `generator.html` | Content shown or emptied without room reserved |
| A scroll bar, or a second heading row | Narrow windows | `fra.html`, `#fra-polar-info`; the main page's scope heading in its narrow mode | A heading that does not shrink |

The first four and the PLL line are the ones a user meets most: the slices jump under the pointer, a sweep's and an FRA
run's axes rescale at each step, and the impedance strip chart's axis changes as readings come. The fixes are of the
kinds already used elsewhere: room reserved for a line, the planned range for a run's axis, hysteresis for a range,
and a check of the pixel size before reallocating a canvas.

"""

PERF = [
    ("## Repeating the measurements\n", SECTION + "## Repeating the measurements\n"),
]

CONTRACT = [
    ("(`keep_axes_bench.py`, below)", "(`keep_axes_bench.py`; performance_review.md, \"Plot areas that stay put, and painting\nonly the plot area\")"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/plot_redraw_notes.py` | performance_review.md's section on plot areas that stay put and on painting only the plot area: what a fixed layout saves, the keepAxes benchmark, the audit of every page's plots and its open findings; interfaces Section 9.9's pointer to it. Run from the repository root. | Historical |\n"
     "| `perf/keep_axes_bench.py` | Benchmark and pixel check of keepAxes in a headless Edge with no GPU and no engine: the repository's plot.js draws a 1200 x 400 scope-like plot with and without keepAxes; pixels compared with a full repaint (also after a label change and a wide stale line), and the time per frame with and without traces. Arguments: the repository root, optionally --frames and --port. | Reusable |\n"
     "| `frontend_edits/layout_polish.py` |"),
]


def apply(path, reps):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for old, new in reps:
        if new in t:  # already applied (a new text may contain its old one)
            continue
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path}: found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("done:", path)


def main():
    apply(Path("notes/framework/performance_review.md"), PERF)
    apply(Path("notes/framework/interfaces.md"), CONTRACT)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
