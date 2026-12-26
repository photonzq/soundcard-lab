r"""One-off edit of notes/framework/webgl_drawing_review.md after the user asked to read it critically, build its
speedups where they make sense and mark each finding's status (fixed, adopted) in the note: a section with every
finding's verdict and status after the summary, a status paragraph at each finding (the four correctness cases, the
optimisations 1 to 4 and the checks), and a section with the measurements of the adopted changes (webgl_review_bench.py,
Figures 1 and 2 from fig_webgl_review_bench.py) before the checks.

    python edit_review_note.py NOTE H1 H2 H3

NOTE is the note's path (the working file, or a copy of HEAD's text for the commit); H1, H2 and H3 are the commits of
the review's items 1, 2 and 3 (edit_webgl_review_speedups.py). Each anchor must occur exactly once.
"""
import sys

FIRST = (
    "No browser, instrument, timing run or GPU trace was used.\n",
    "No browser, instrument, timing run or GPU trace was used for the review itself. Each finding's verdict and status\n"
    "follow in the next section, and the measured effect of the adopted changes near the end; both come from the code\n"
    "at `@H3@` and a headless Edge.\n",
)

STATUS_SECTION = r"""## Every finding was checked against the code

Each finding was checked against the code before anything changed, so that every change rests on a cost or a fault
that the code confirms, and the costs were then measured in a headless Edge (the section
[The adopted changes save the scan and the rebuilds](#the-adopted-changes-save-the-scan-and-the-rebuilds)). The
sections below repeat each finding's status where they describe it. Adopted means built as the review proposes, in
the commit named; open means confirmed and not yet fixed; deferred means left for a later decision, for the reason
its section gives.

| # | Finding | Section | Verdict | Status |
| --- | --- | --- | --- | --- |
| 1 | `PICTURE_FS` converts the colour index to an integer before the clamp | Correctness case 1 | Confirmed in the code; Direct3D 11 saturates the conversion, so the colour is right there | Open |
| 2 | A retired tile's context loss selects 2D for its replacement | Correctness case 2 | Confirmed in a browser | Open |
| 3 | The first frame after a switch to 2D inside `sgPrepare` goes to the retired recorder | Correctness case 3 | Confirmed in the code; one frame | Open |
| 4 | `glAdd` leaves the key valid after a skipped push | Correctness case 4 | Confirmed in the code | Open |
| 5 | Linear Auto scans every kept level at each draw, and a new high forces a rebuild of every row | Optimisation 1 | Confirmed and measured | Adopted, `@H1@` |
| 6 | The levels' key holds the plot's placement, so a change of the time axis alone rebuilds every row | Optimisation 2 | Confirmed and measured | Adopted, `@H2@` |
| 7 | The rebuild makes an array of the whole ring beside the texture's store | Optimisation 2 | Confirmed | Adopted, `@H2@` |
| 8 | The waterfall's one-second timer draws a frame every second | Optimisation 3 | Confirmed and measured | Adopted, `@H3@` |
| 9 | A pointer move redraws the whole spectrogram for the crosshair | Optimisation 3 | Confirmed in the code | Deferred |
| 10 | The perspective grid builds its ticks twice and sends its buffer at every frame | Optimisation 3 | Confirmed in the code | Deferred |
| 11 | Oblique positions outside the tile could be culled | Optimisation 3 | Not measured | Deferred |
| 12 | The break flag could be an instance attribute | Optimisation 3 | Not measured | Deferred |
| 13 | `forwardWaterfall` copies the rows that the main page has already copied | Optimisation 4 | Confirmed in the code | Deferred |

"""

CASE1 = (
    "   steps, Top and extreme overload.\n",
    r"""   steps, Top and extreme overload.

   **Status: open.** The conversion stands in `PICTURE_FS` ([sgramgl.js](../../frontend/web/sgramgl.js)) as
   `clamp(int(floor(idx + 0.5)), 0, 255)`. The GLSL ES 3.00 specification defines the conversion of a float to an
   `int` only as dropping the fractional part and gives no result for a value beyond the range of `int`
   ([The OpenGL ES Shading Language 3.00, revision 6, Section 5.4.1, p. 61](https://registry.khronos.org/OpenGL/specs/es/3.0/GLSL_ES_Specification_3.00.pdf)),
   so the clamp after it cannot be relied on. The index exceeds $2^{31}-1$ when
   $255\,A_\mathrm{ref}\,10^{L/20}/A_\mathrm{top} > 2^{31}-1$, with $L$ the level in dBFS with its offset,
   $A_\mathrm{ref}$ the amplitude of 0 dBFS in the axis's unit ($1/\sqrt{2}$ in FS rms) and $A_\mathrm{top}$ the
   linear Top. At $L = 0$ dBFS in FS rms this needs
   $A_\mathrm{top} < 255/(\sqrt{2} \times 2\,147\,483\,647) = 8.40 \times 10^{-8}$ FS, and at the smallest Top,
   $10^{-9}$ FS, every level above $20\log_{10}(2\,147\,483\,647 \times 10^{-9} \times \sqrt{2}/255) = -38.5$ dBFS
   exceeds it. In a headless Edge whose WebGL runs on Direct3D 11 through ANGLE, with Top at $10^{-9}$ FS and every
   kept row a tone of 0 dBFS, all the pixels along a line across the picture showed the palette's last entry, the
   frequency grid's lines apart ([correctness_probe.py](scripts_archive/webgl_review/correctness_probe.py)): that
   back end saturates the conversion, and other back ends need not. Clamping the floating index before the
   conversion, `int(clamp(floor(idx + 0.5), 0.0, 255.0))`, removes the dependence.

""",
)

CASE2 = (
    "   Automatic and WebGL, deliver an old loss event, then lose the active context. Only the latter should\n"
    "   select 2D.\n",
    r"""   Automatic and WebGL, deliver an old loss event, then lose the active context. Only the latter should
   select 2D.

   **Status: open.** Confirmed in a headless Edge
   ([correctness_probe.py](scripts_archive/webgl_review/correctness_probe.py)): with the spectrogram drawn by WebGL
   under Automatic, switching the display setting to WebGL drew with WebGL at once and in 2D, with `sgGl.failed`
   set, ten frames and 300 ms later; switching back to Automatic drew with WebGL again. `dispose()` calls
   `loseContext()`, the browser fires `webglcontextlost` at the retired canvas in a later task, and the listener
   that `SgramGl.area` added to that canvas calls the page's `lost` callback whether or not the area is still in
   use: `sgGlLost` on the main page, `glFail` in the waterfall window, whose renderer switch works the same way. A
   switch between Automatic and WebGL therefore ends in 2D until the next change of a display setting. The fix
   ignores the event in a disposed area, with a flag that `dispose()` sets and the listener tests.

""",
)

CASE3 = (
    "   Force a small limit with held data and inspect the first fallback frame.\n",
    r"""   Force a small limit with held data and inspect the first fallback frame.

   **Status: open.** Confirmed in the code. `drawSpectrogram` takes `c = P.ctx` and the inner rectangle before it
   calls `sgPrepare`, which replaces the tiles at once (`sgGlApply`, then `Plot.useGl`) when `gl.fits(F, sg.cap)`
   fails; the 2D blit then goes to the retired recorder, whose `drawImage` does nothing. The redraw that `sgGlApply`
   requests comes at the next animation frame, since the scheduler keeps requests made during a draw for the next
   frame ([display.js](../../frontend/web/display.js), `scheduler`), so one frame shows no picture. It takes a
   picture wider, or a history longer, than the largest texture the graphics processor allows. The fix draws again
   when `sgPrepare` has changed the renderer: `if (P.ctx !== c) return drawSpectrogram();` after the call.

""",
)

CASE4 = (
    "   then compare the newest level and flag with the CPU slice.\n",
    r"""   then compare the newest level and flag with the CPU slice.

   **Status: open.** Confirmed in the code: `glAdd` ([waterfall.js](../../frontend/web/waterfall.js)) returns
   without a push when the rows' key differs from `glState.key` and leaves that key as it was, so that a return to
   the old settings before the next draw finds it equal in `glFill`, which keeps the ring without the rows skipped.
   It takes two changes of the setting within one frame interval, which a low frame-rate limit lengthens. The fix
   clears `glState.key` when `glAdd` skips a push, so that the next draw fills the ring again.
""",
)

OPT1 = (
    "continue writing reduced levels while the scale is pending. Canvas 2D still needs to repaint its colours.\n",
    r"""continue writing reduced levels while the scale is pending. Canvas 2D still needs to repaint its colours.

**Status: adopted** in `@H1@`. `sgAddRows` keeps each row's largest level in `sg.rowMax`, in the row's slot, as the
row arrives; `sgPrepare` takes the largest of the valid slots' maxima at every draw, at most 4096 values, and forms
Auto's top from it as this section describes: the offset and reference applied, the −299 dBFS guard, the 1–2–5
rounding and `linAutoTop`'s hysteresis. An overwritten peak leaves the scale, and tied peaks stay. The maxima are
kept in every mode rather than built on entering Auto: their upkeep is $B$ comparisons a row, 1025 at a 2048-point
FFT or about $10^5$ a second at 100 rows a second, and a lazy build would need its own invalidation at every reset
of the ring. A new high leaves `sg.key` alone in `sgAddRows`: the key holds Auto's top, which `sgPrepare` recomputes
at every draw, so the next batch is written as it arrives, and the draw then changes the scale's uniforms with WebGL
or repaints the image in 2D. Figure 1 gives the redraw and a new high before and after the change.
""",
)

OPT2 = (
    "slots by `count`. Keep the existing batched path for ordinary arrivals.\n",
    r"""slots by `count`. Keep the existing batched path for ordinary arrivals.

**Status: adopted** in `@H2@`, both parts. The levels' key holds the frequency columns alone: $F$, $f_0$ and $f_w$
(`sg.f0`, `sg.fw`) with the axis type and limits, the input rate, the bin count and spacing and the capacity. The
drawing key need not hold the placement either: `picture` takes the inner rectangle at every draw, and the 2D image
of $F$ by $C$ pixels is blitted into it with a transform made at every draw, so neither keeps anything of the
placement between draws; the orientation, which enters only that drawing (`classic` in `picture`, the transform in
2D), leaves the key with it. A change of the time axis alone therefore keeps every row's reduction, in WebGL
(`glColKey`) and in 2D (`sg.key`), while a stale mirror or a new context still rebuilds. The rebuild reduces each
kept row straight into its slot of the texture's store (`rowTarget`), sent at the flush in a run or two of slots, so
that the array of the whole ring is not made: 30 MiB less during a rebuild at this section's $F = 1920$, $C = 4096$.
""",
)

OPT3_1 = (
    "  lines and update the readout separately, provided pin marks, optional slices and pending data still redraw.\n",
    r"""  lines and update the readout separately, provided pin marks, optional slices and pending data still redraw.

  **Status:** the timer **adopted** in `@H3@`. It asks for a frame only for the repaint once the slices have
  stopped and when the stale mark's state differs from the one the last frame drew (`staleShown()` against
  `staleDrawn`); a new row's frame takes the mark away, and the hello goes out every second as the opener's
  handshake. An idle window draws no frame. The cursor-only update on the main page **deferred**: with Auto's scan
  gone a redraw takes 0.8 ms with WebGL and 2.0 ms in 2D (Figure 1), which leaves a separate path little to save,
  and that path would need its own care for pins, slices and pending rows.

""",
)

OPT3_2 = (
    "  Reproject labels on camera changes and read the canvas offsets once before writing label styles.\n",
    r"""  Reproject labels on camera changes and read the canvas offsets once before writing label styles.

  **Status: deferred.** Both points hold in the code: `perspectiveSegments` and `perspectiveLabels` each call
  `perspectiveTicks`, and `render` sends the grid's segments with `bufferData` at every frame. The grid is small
  beside the slices' 2,400,000 vertices of a frame at $M = 2000$, $P = 200$, and an idle window draws no frames, so
  the grid is drawn only with new slices or a turn of the camera.

""",
)

OPT3_3 = (
    "  Include the shader's extended joins and the snapped frame edges before using a bound for drawing.\n",
    r"""  Include the shader's extended joins and the snapped frame edges before using a bound for drawing.

  **Status: deferred.** A bound that misses the strokes' extended joins or the frame's snapped edges would drop
  slices that still show, and the saving applies only to oblique views whose front lies past the frame.

""",
)

OPT3_4 = (
    "  the Z offset. Repeated reads of one texel may already be cheap.\n",
    r"""  the Z offset. Repeated reads of one texel may already be cheap.

  **Status: deferred**, as the bullet advises: no measurement shows the flag's reads to cost time.
""",
)

OPT4 = (
    "before any spill. Reducing retained data would affect frequency zoom and history. Treat that as a separate\n"
    "design decision.\n",
    r"""before any spill. Reducing retained data would affect frequency zoom and history. Treat that as a separate
design decision.

**Status: deferred.** The copy that `forwardWaterfall` makes while the window is open moves $4B$ bytes of levels and
one flag byte a row. At $f_s$ samples a second, a hop of $H = N(1-o)$ samples and $B = N/2+1$ bins, with the
row-rate limit not reached, that is $(f_s/H)\,4B = 4f_s(N/2+1)/(N(1-o)) \approx 2f_s/(1-o)$ bytes a second:
$2 \times 48\,000/0.25 = 384\,000$ bytes a second at 48 kHz and 75 % overlap, whatever $N$, a copy of well under a
millisecond a second. A single transfer of the message's buffer would save it at the price of tracking every reader
of that buffer. The memory at the largest FFT lengths is the separate decision this section names.
""",
)

MEASURED = r"""## The adopted changes save the scan and the rebuilds

The counts above give the work each change removes; a running page shows what that work costs in a draw and in
processor time. [webgl_review_bench.py](scripts_archive/webgl_review/webgl_review_bench.py) serves two copies of
`frontend/web` statically, one with `app.js` and `waterfall.js` before the changes and one after, to a headless Edge
at 1400 by 900 CSS px and a pixel ratio of 1, with the graphics processor (WebGL on Direct3D 11) and with
`--disable-gpu` (2D). The main page's spectrogram holds 60 s of history, 4096 rows of 1025 bins (a 2048-point FFT at
48 kHz, a row every 512 samples), in linear Auto, filled with made-up rows. The script times a redraw with no new row
(30 times), a new high followed by an ordinary message and the draw (7 times), the time axis alone (7 times) and, as
a control, the whole rebuild (7 times). For the time axis alone it minimizes the scope's panel, so that the
spectrogram's picture grows from 192 to 313 px high at a width held at 897 px; a height set on the canvas itself
does not do, since the panel's flex layout sets the canvas's height
([resize_probe.py](scripts_archive/webgl_review/resize_probe.py)). It then streams 30 messages a second, 93.75 rows
a second, for 10 s while it reads the processor time of Edge's renderer and graphics processes, and last leaves the
3D waterfall window idle for 10 s after its stale mark has come. Before and after alternate over two rounds in each
mode, so that a drift of the computer's speed falls on both; the whole computer's load, Edge included, lay between
15 % and 36 % of its eight logical processors in the measured windows. The table gives the medians of both rounds'
samples.

| Step | WebGL, before | WebGL, after | 2D, before | 2D, after |
| --- | ---: | ---: | ---: | ---: |
| Redraw with no new row, ms (60 samples) | 7.5 | 0.8 | 6.9 | 2.0 |
| New high, an ordinary message and the draw, ms (14) | 44.3 | 1.3 | 156.2 | 138.2 |
| Time axis alone, 192 to 313 px, ms (14) | 42.7 | 1.5 | 144.9 | 2.6 |
| Whole rebuild, the control, ms (14) | 41.3 | 37.3 | 148.6 | 139.9 |
| Stream, renderer and graphics processes, % of one core (each round) | 59.2, 46.0 | 28.1, 29.1 | 54.3, 43.0 | 30.2, 29.5 |
| Idle waterfall, frames a second | 1.0 | 0 | 1.0 | 0 |
| Idle waterfall, renderer and graphics processes, % of one core (each round) | 0.8, 0.3 | 0.3, 0.3 | 2.0, 1.4 | 0.6, 0.5 |

![Figure 1](figures/webgl_review_times.png)

*Figure 1. The spectrogram's draws before and after the changes, median times on a logarithmic axis, with WebGL on
the graphics processor and in 2D (`--disable-gpu`), for 4096 rows of 1025 bins in linear Auto: a redraw with no new
row, a new high, the time axis alone (192 to 313 px) and the whole rebuild as the control. Data:
`scripts_archive/webgl_review/webgl_review_bench.py`; drawing: `scripts_archive/webgl_review/fig_webgl_review_bench.py`.*

With WebGL the redraw takes 0.8 ms after the change against 7.5 ms before it (Figure 1). The difference is Auto's
scan of the kept levels, $t_\mathrm{scan} = 7.5 - 0.8 = 6.7$ ms, or $6.7\ \mathrm{ms}/(4096 \times 1025) = 1.6$ ns a
level. At the stream's $r = 30$ draws a second it comes to $r\,t_\mathrm{scan} = 30 \times 6.7\ \mathrm{ms} = 0.20$ s
a second, a fifth of a core: most of the 24 points by which the stream's renderer and graphics processes fall with
WebGL, from a mean of 52.6 % of a core to 28.6 % (Figure 2). In 2D the scan comes to
$30 \times (6.9 - 2.0)\ \mathrm{ms} = 0.15$ s a second, most of the 19 points, from 48.7 % to 29.9 %.

A new high cost 44.3 ms with WebGL before the change, about the control's 41.3 ms: the next batch found the key
cleared, and the draw reduced and sent every row again. After it, the draw changes the scale's uniforms alone, 1.3
ms. In 2D the colours are painted into the image, so a new high repaints every row, 138 to 156 ms before and after
alike; `linAutoTop`'s hysteresis keeps such repaints rare, since the top moves only when a peak passes its 1–2–5
step or the values fall below a third of it. The time axis alone cost the whole rebuild while the key held the plot's
placement, 42.7 ms with WebGL and 144.9 ms in 2D; keyed by the frequency columns it costs a redraw, 1.5 and 2.6 ms.
The whole rebuild keeps its time: 41.3 ms with WebGL before the change, the 6.7 ms scan included, against 37.3 ms
after it. The reduction of $4096 \times 1025$ levels and the upload set it, and leaving out the array of the whole
ring, $4 \times 897 \times 4096 = 14\,696\,448$ bytes here, saves memory rather than time.

![Figure 2](figures/webgl_review_stream.png)

*Figure 2. The processor time of Edge's renderer and graphics processes while 30 messages a second, 93.75 rows, stream
into the spectrogram, before and after the changes, with WebGL and in 2D: bars the mean of two 10 s rounds, dots each
round. Data: `scripts_archive/webgl_review/webgl_review_bench.py`; drawing:
`scripts_archive/webgl_review/fig_webgl_review_bench.py`.*

The idle waterfall window drew one frame a second before its change and none after it. With WebGL a frame of its 60
slices cost little: 0.3 % to 0.8 % of a core against 0.3 % with no frame drawn. In 2D the window took 1.4 % to 2.0 %
against 0.5 % to 0.6 %.

"""

CHECKS = (
    "the back of the box. Compare colours against the intended time reduction for each renderer.",
    r"""the back of the box. Compare colours against the intended time reduction for each renderer.

**Status:** the page logic check holds the adopted changes' cases: each row's maximum kept with its slot, Auto's top
from the largest of them, a new high leaving the key until the draw, a peak leaving the ring as its rows are
overwritten, and the key kept under a change of the time axis alone. The waterfall logic check holds the timer's: no
frame with the stale mark drawn already, one when the mark comes, none at the next second. Both pass at `@H3@`, as do
the spectrogram, waterfall and tile render checks, run unchanged. The render checks' cases for the review's other
findings are open, as are the four correctness cases.""",
)

SUMMARY = (
    "give the same scale while limiting the redraw scan to at most 4096 values.\n",
    "give the same scale while limiting the redraw scan to at most 4096 values. **Status: adopted** in `@H1@`\n"
    "(finding 5 below).\n",
)

INSPECTION = (
    "These cases were identified by inspection. Their visible effects still need to be checked.\n",
    "These cases were identified by inspection. Cases 1 and 2 were then run in a headless Edge; each case's status\n"
    "gives the result.\n",
)

RANKING = (
    "The relative effect on frame time remains open.\n",
    "The effect of the adopted changes on frame time is measured near the end of the note.\n",
)

PAIRS = [
    FIRST, SUMMARY, INSPECTION, RANKING,
    ("## From a measurement to a frame\n", STATUS_SECTION + "## From a measurement to a frame\n"),
    CASE1, CASE2, CASE3, CASE4, OPT1, OPT2, OPT3_1, OPT3_2, OPT3_3, OPT3_4, OPT4,
    ("## Checks for a later implementation\n", MEASURED + "## Checks for a later implementation\n"),
    CHECKS,
]


def main():
    path, h1, h2, h3 = sys.argv[1:5]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in PAIRS:
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]!r}")
        t = t.replace(a, b.replace("@H1@", h1).replace("@H2@", h2).replace("@H3@", h3))
    if "@H" in t:
        sys.exit("a commit placeholder left")
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


if __name__ == "__main__":
    main()
