"""interfaces.md Section 9.8: the plots that stream as built (main page correlation and slices, Meters trend and
histogram, Impedance strip chart, lock-in strip chart, X-Y and phasor), the lock-in's own copy of the zoom code (the
user's choice), a second y axis, the streaming time in absolute time, and the user's request of 2026-12-13 that the
scope and the spectrum get the zoom next; BUILDING.md and frontend/README.md on the render check's pages.
Usage: python edit_docs_zoom_streams.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, f"{rel}: {n} matches for: {old[:80]!r}"
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} edited;", "CRLF" if crlf else "LF")


edit("notes/framework/interfaces.md", [
    ("""**Which plots.** Every plot drawn with `Plot` (`plot.js`) that is not the main page's scope, spectrum or spectrogram
or the generator page's preview, which keep their scale controls (Section 9.2) and their streams:""",
     """**Which plots.** Every plot drawn with `Plot` (`plot.js`) that is not the main page's scope, spectrum or spectrogram
or the generator page's preview, which keep their scale controls (Section 9.2) and their streams. The user has since
asked (2026-12-13) for the scope and the spectrum to have the zoom too, next; how it meets their scale controls,
cursors and trigger is to be written here before they are built:"""),
    ("""Dropping a view also empties its group's list of steps. A plot whose x axis streams (a strip chart, the meters' trend) stops following time while x is zoomed, and
follows it again at Home; a y zoom alone keeps it following.""",
     """Dropping a view also empties its group's list of steps. A plot whose x axis streams (a strip chart, the meters' trend)
stops following time while x is zoomed, and follows it again at Home; a y zoom alone keeps it following.

**Time that streams, as built.** Such a plot hands the zoom its home range in absolute time, ending at its newest value:
the Meters trend in the values' own times (seconds of the clock), the Impedance strip chart in the readings' times, the
lock-in strip chart in the history's frame times, and the spectrogram's bin slice in rows since its ring was last
reset times the row interval (`sg.total`). An x view is then a fixed stretch of that time, so that while x is zoomed
the picture holds still as values arrive, and its labels count back from the newest value (from now on the trend), so
that they say how long ago what is shown happened. The values after a view that ends before the newest are neither
drawn nor taken into the y range, except the first, which carries the line to the edge; a y axis that is not zoomed
keeps the page's own automatic range over the values in the time drawn. Values that leave the plot's buffer leave the
view empty. The spectrogram's ring starting again (another FFT length, row interval or channel) drops the bin slice's x
view, since its time starts again.

**A second y axis.** The Meters trend can show a second unit on a right-hand axis. A rectangle that takes y takes the
same rows of pixels on the second axis (`home.y2`, `yView2`); Undo, Home and the dropping of y act on both."""),
    ("""`view(home)`, with home = {x, y, xlog, ylog}, returns {x, y, zoomed, xZoomed, yZoomed}, the range to draw and which
axes are drawn over a view;""",
     """`view(home)`, with home = {x, y, xlog, ylog} and y2, y2log for a second y axis, returns {x, y, zoomed, xZoomed,
yZoomed, y2, y2Zoomed}, the range to draw and which axes are drawn over a view;"""),
    ("""`logTicks(a, b)` and `zoomFrequencyTicks(a, b, pixelsPerDecade)` give the grid of any range, so that the pages work
their grids out from the range they draw.""",
     """`logTicks(a, b)` and `zoomFrequencyTicks(a, b, pixelsPerDecade)` give the grid of any range, and
`zoomFrequencyGrid(P, range, log)` draws a zoomed frequency axis along x, so that the pages work their grids out from the
range they draw. The zoom buttons go into the plot's heading before its `.scales` group, else before its first single
`.scale` control (the lock-in's strip chart), else before its window buttons; a plot without a heading of its own (the
cross box's correlation, the spectrogram's two slices, the Meters trend and histogram) has an empty `.plot-head` above
its canvas for them."""),
    ("""`lockin.js` does not load `plot.js` (Section 9.2), so it gets the same code or starts to load the file. Two checks:
`frontend/checks/zoom_logic_check.js`, in Node against stand-ins, covers the pixel-to-value conversions on both kinds
of axis, the four rules of the rectangle, Zoom turning off after a rectangle, the equal scales, the shared x, Undo,
Home, the dropping of a view, Escape, the buttons alone and shared, the click after a rectangle and the grids;
`frontend/checks/zoom_render_check.py`, in a headless Microsoft Edge with a fresh temporary profile and no engine or
gateway, serves the pages itself, gives the six pages of results made-up results, drags rectangles over their canvases
with the mouse, checks each view against its rectangle within 1 px, the shared x, the equal scales, the views dropped
and the page gestures kept out, and saves a screenshot of each stage.""",
     """`lockin.js` does not load `plot.js` (Section 9.2): both declare `class Plot`. As the user chose, it holds its own copy
of the zoom code, the section of `plot.js` from its heading to its end marker, the same text; the grids of zoomed
frequency axes stay after the marker, in `plot.js` only. Its own `Plot` draws "zoomed" with `zoomedMark(right, top)`
at the top right of the plot area, left of "held" while held, since the strip chart's names of its lines take the top
left; the phasor diagram puts it at the bottom right of its square, whose top corners hold the names and the unit.
The X-Y plot and the phasor diagram draw in a centred square, so their zooms are given a stand-in for the square's
place (`polarSquare`, `phasorSquare`) that each drawing updates. Two checks: `frontend/checks/zoom_logic_check.js`, in
Node against stand-ins, first compares the two copies' text and then runs on each: the pixel-to-value conversions on
both kinds of axis, the four rules of the rectangle, Zoom turning off after a rectangle, the equal scales, the shared
x, Undo, Home, the dropping of a view, Escape, the buttons alone and shared, the click after a rectangle, a second y
axis, an x axis that streams, and the grids; `frontend/checks/zoom_render_check.py`, in a headless Microsoft Edge with
a fresh temporary profile and no engine or gateway, serves the pages itself, gives the six pages of results and the
main, Meters, Impedance (strip chart) and lock-in pages made-up data, drags rectangles over their canvases with the
mouse, checks each view against its rectangle within 1 px, the shared x, the equal scales, the second axis, time that
holds still while zoomed and follows at Home, the views dropped and the page gestures kept out, and saves a screenshot
of each stage (`--pages` runs some of them)."""),
    ("""Built so far: `Zoom` and both checks, and the plots of results on all six pages, every plot named in the table for
them except the Impedance strip chart, which streams.""",
     """Built so far: `Zoom` and both checks, the plots of results on all six pages, and the plots that stream and the others
in the table: the cross box's correlation, the spectrogram's slices, the Meters trend and histogram, the Impedance
strip chart, and the lock-in's strip chart, X-Y plot and phasor diagram. Next, at the user's request: the scope and the
spectrum."""),
    ("""**Zoomed, not whole.** A plot drawn over a view shows "zoomed" at the top left of its area in the secondary text
colour on the plot area's colour, so that part of a range is not taken for all of it; the top right is where a held
plot shows "held" (usability review 6.8).""",
     """**Zoomed, not whole.** A plot drawn over a view shows "zoomed" at the top left of its area in the secondary text
colour on the plot area's colour, so that part of a range is not taken for all of it; the top right is where a held
plot shows "held" (usability review 6.8). The lock-in page places it otherwise (see Code below).

**What drops a view on the pages that stream.** The cross box's Lag range drops the correlation's x view, another
form of the cross-spectrum its y view; another kind of frequency axis drops the row slice's x view, another level unit
both slices' y views; the trend's span drops its x view, another pair of axis units its y views; the histogram's
range, Fit and units drop its x view, its Plot and scale lists its y view; the Impedance strip chart's span drops its x
view, another quantity its y view; the lock-in strip chart's time span drops its x view, its y scale control, another
quantity, other lines or another unit its y view; another unit drops the X-Y plot's and the phasor diagram's views."""),
])

edit("BUILDING.md", [
    ("""`zoom_render_check.py` serves the pages of results itself with made-up results and drags zoom rectangles over their
plots in the same headless browser.""",
     """`zoom_render_check.py` serves the pages itself with made-up results and data and drags zoom rectangles over their
plots in the same headless browser."""),
])

edit("frontend/README.md", [
    ("""gives the FRA, Filters, Impedance, Calibration and Sweeps pages and the generator's filter editor made-up results,
drags rectangles over their plots with the mouse, checks each view against its rectangle within 1 px, and saves
screenshots (in a new temporary folder, or `--out`).""",
     """gives the FRA, Filters, Impedance, Calibration and Sweeps pages, the generator's filter editor, and the main page's
correlation and slices, the Meters trend and histogram, the Impedance strip chart and the lock-in's plots made-up
results and data, drags rectangles over their plots with the mouse, checks each view against its rectangle within
1 px and that a streaming time holds still while zoomed, and saves screenshots (in a new temporary folder, or `--out`;
`--pages` runs some of them)."""),
])
