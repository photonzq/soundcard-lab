"""interfaces.md Section 9.8, BUILDING.md and frontend/README.md: the zoom of the result plots as built.
- 9.8: the table corrected (Filters impulse and step zoom apart; the Impedance complex plane is linear; Calibration's
  two plots share one heading); the buttons' ids and shared buttons; Escape before a page's own; the click after a
  rectangle; the mark at the top left; the resets as built; the grid under a zoom; the other gestures kept out; the
  Code paragraph as the code is; the impulse trace's joined columns; the order of work as done.
- BUILDING.md and README: zoom_render_check.py (and zoom_logic_check.js in the README).
Usage: python edit_docs_zoom_built.py <repository root>"""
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
    ("""| Impedance | Nyquist; strip chart | equal scales; time (streams) | no |""",
     """| Impedance | complex plane; strip chart | linear, Re and Im ranged apart as drawn; time (streams) | no |"""),
    ("""| Filters | impulse, step | time | yes |""",
     """| Filters | impulse; step | linear time; logarithmic time | no |"""),
    ("""| Calibration | response, phase | log frequency | yes |""",
     """| Calibration | gain, phase (one heading) | log frequency | yes |"""),
    ("""Each has a title and an `aria-label`: "Zoom: drag a rectangle over the plot", "Undo the last zoom", "Show the whole
range". On a narrow plot they move below the title with the scale controls (Section 9.2).""",
     """Each has a title and an `aria-label`: "Zoom: drag a rectangle over the plot", "Undo the last zoom", "Show the whole
range". Their ids are the canvas's id followed by `-zoom`, `-undo` and `-home` (`fra-magnitude-zoom`); `fra-zoom`
stays the FRA impulse's Full record. Plots under one heading (the Calibration page's gain and phase) share one set:
Zoom arms the rectangle on each, the plot it is drawn on takes it, and Zoom turns off for both. The headings of the
result pages do not wrap: the cursor readout beside the buttons gives them room, cut with an ellipsis, as it does for
the other controls."""),
    ("""Zoom turns off once a rectangle has been taken (rules 1 to 3), so that each press of the magnifier gives one zoom
and the plot's own gestures return at once; to zoom further, press it again. Escape during a drag drops the rectangle
and turns Zoom off, as does Zoom pressed again before a drag; a click (rule 4) leaves it on. The secondary button is
left to the browser.""",
     """Zoom turns off once a rectangle has been taken (rules 1 to 3), so that each press of the magnifier gives one zoom
and the plot's own gestures return at once; to zoom further, press it again. Escape during a drag drops the rectangle
and turns Zoom off, as does Zoom pressed again before a drag; a click (rule 4) leaves it on. Escape is heard in the
capture phase, before a page's own Escape, and marked handled, so that it does not also shut the dialog that holds
the plot (the generator's filter editor); every plot whose Zoom is on hears it. The click that the browser sends
after the button's release belongs to the rectangle (or to the click of rule 4) and is kept from the page. The
secondary button is left to the browser."""),
    ("""New data and new settings.** A view stays while the values change: a new measurement, a filter being edited, more
points of a sweep, so that a zoomed detail can be watched as it changes. It is dropped, for that axis, when what the
axis shows changes: another quantity or unit system (the impedance's primary from resistance to inductance, the Units
list, a delay that is now a phase), a scale control of that axis pressed (Section 9.2), or the FRA page's Full record
switched.""",
     """New data and new settings.** A view stays while the values change: a new measurement, a filter being edited, more
points of a sweep, so that a zoomed detail can be watched as it changes. It is dropped, for that axis, when what the
axis shows changes: another quantity or unit system (the impedance's primary from resistance to inductance, the Units
list, a delay that is now a phase), a scale control of that axis pressed (Section 9.2), or the FRA page's Full record
switched. As built, the views dropped are: on the FRA page a plot's y when its unit changes (the Units list, the
stored response compared as a difference or a ratio, the group delay's view kept in seconds so that it outlives a
change between ms and µs), the phase's y when it is wrapped or unwrapped, the loop plot's view when Nyquist and
Nichols are switched or the ratio they are in changes, or a Range is chosen (the Nyquist plot's scale control), and
the impulse's view at Full record (or Fit gate), its y when its unit changes; on the Filters page the phase's y at
Wrapped; in the filter editor the map's view at another plane; on the Impedance page the primary's and secondary's y
at another representation; on the Sweeps page the shared x at another axis kind or unit, a plot's y at another unit.
Dropping a view also empties its group's list of steps."""),
    ("""**Zoomed, not whole.** A plot drawn over a view shows "zoomed" at the top right of its area in the secondary text
colour, as a held plot shows "held" (usability review 6.8), so that part of a range is not taken for all of it.""",
     """**Zoomed, not whole.** A plot drawn over a view shows "zoomed" at the top left of its area in the secondary text
colour on the plot area's colour, so that part of a range is not taken for all of it; the top right is where a held
plot shows "held" (usability review 6.8).

**The grid under a zoom.** An axis that is not zoomed keeps its page's own grid. A zoomed logarithmic frequency axis
has the lines of `logTicks`: over a decade or more the 1, 2 and 5 of each decade, labelled as on the whole axis; over a
third of a decade to a decade the 1 to 9, each labelled to its digit (3k); below a third of a decade a linear grid
labelled to its step (1.25k). `Plot.gridX` leaves out labels that would overlap. A zoomed logarithmic y axis (the
Impedance |Z|; the Filters group delay, which is $\\log_{10}$ of seconds drawn linearly) labels the 2 and 5 of a decade
only where a decade is at least 54 px tall: `Plot.roomY` keeps labels 16 px apart and works from the bottom, and 1 to 2
and 5 to 10 are $\\log_{10} 2 \\approx 0.301$ of a decade, so that a decade's label is never dropped for theirs. A zoomed
linear axis has the 1-2-5 step of `linearTicks`; a zoomed phase narrower than 135° leaves its 45° multiples for it."""),
    ("""**Other gestures on the plots.** The cursor readouts that follow the pointer keep working while Zoom is on. The
dragging that a plot already has, the FRA impulse gate's edges, is suspended while Zoom is on and returns with the
rectangle that turns it off.""",
     """**Other gestures on the plots.** The cursor readouts that follow the pointer keep working while Zoom is on, and read
the range as drawn; the Sweeps cursor searches only the points inside the plot area, and the Impedance complex plane's
cursor its axes as drawn (before, the values' extremes). The dragging that plots already have (the FRA impulse gate's
edges, the Filters page's corners on the magnitude plot) does not start while Zoom is on and returns with the
rectangle that turns it off; the click that pins the Impedance cursor is kept from the page when it ends a rectangle
or falls while Zoom is on. A zoom left the FRA impulse with a few samples in each pixel column, whose columns were
drawn unjoined and showed as dashes where the trace is steep; each column is now drawn from one extreme to the other
in the order they come and joined to the column before."""),
    ("""**Code.** A class `Zoom` in `plot.js`, made by `new Zoom(plot, {x, y, equal, group, onChange})`: `view(home)` gives the
range to draw, `reset(axis)` drops an axis's view, `undo()` and `home()` act on its group; `zoomButtons(prefix, zoom)`
wires the heading's buttons `<prefix>-zoom`, `<prefix>-undo` and `<prefix>-home`. `linearTicks(a, b, n)` and
`logTicks(a, b, pixels)` give the grid of any range, so that the pages work their grids out from the range they draw.
`lockin.js` does not load `plot.js` (Section 9.2), so it gets the same code or starts to load the file. A check,
`frontend/checks/zoom_logic_check.js`, covers the pixel-to-value conversions on both kinds of axis, the four rules of
the rectangle, Zoom turning off after a rectangle, the equal scales, the shared x, Undo, Home and the dropping of a
view.""",
     """**Code.** In `plot.js`, a class `Zoom` made by `new Zoom(plot, {equal, group, onChange})`, kept as `plot.zoom`:
`view(home)`, with home = {x, y, xlog, ylog}, returns {x, y, zoomed, xZoomed, yZoomed}, the range to draw and which
axes are drawn over a view; `xAt(px)` and `yAt(py)` give the value under a pixel of the last draw; `reset(axis)` drops
an axis's view and its group's steps, drawing nothing; `undo()` and `home()` act on its group (`ZoomGroup`).
`zoomButtons(prefix, zoom)`, or with a list of a group's Zooms under one heading, wires the heading's buttons
`<prefix>-zoom`, `<prefix>-undo` and `<prefix>-home`, making them where the page's HTML has none. `linearTicks(a, b, n)`,
`logTicks(a, b)` and `zoomFrequencyTicks(a, b, pixelsPerDecade)` give the grid of any range, so that the pages work
their grids out from the range they draw. A page script declares no top-level name that `plot.js` declares: the Sweeps
page's own `logTicks` (the 1, 2 and 5 of each decade) replaced the one of `plot.js` until it was renamed `decadeTicks`.
`lockin.js` does not load `plot.js` (Section 9.2), so it gets the same code or starts to load the file. Two checks:
`frontend/checks/zoom_logic_check.js`, in Node against stand-ins, covers the pixel-to-value conversions on both kinds
of axis, the four rules of the rectangle, Zoom turning off after a rectangle, the equal scales, the shared x, Undo,
Home, the dropping of a view, Escape, the buttons alone and shared, the click after a rectangle and the grids;
`frontend/checks/zoom_render_check.py`, in a headless Microsoft Edge with a fresh temporary profile and no engine or
gateway, serves the pages itself, gives the six pages of results made-up results, drags rectangles over their canvases
with the mouse, checks each view against its rectangle within 1 px, the shared x, the equal scales, the views dropped
and the page gestures kept out, and saves a screenshot of each stage."""),
    ("""**Order of work.** `Zoom` and its check; then the plots of results (FRA, Filters, the generator's filter editor,
Impedance, Calibration, Sweeps); then the main page's correlation and slices, the histogram, and the plots that stream.""",
     """**Order of work.** `Zoom` and its check; then the plots of results (FRA, Filters, the generator's filter editor,
Impedance, Calibration, Sweeps); then the main page's correlation and slices, the histogram, and the plots that stream.
Built so far: `Zoom` and both checks, and the plots of results on all six pages, every plot named in the table for
them except the Impedance strip chart, which streams."""),
])

edit("BUILDING.md", [
    ("""`generator_render_check.py` and `passthrough_render_check.py` render the
generator page in a headless browser against a stand-in gateway and need Edge or Chrome (`SCM_BROWSER` names another).""",
     """`generator_render_check.py` and `passthrough_render_check.py` render the
generator page in a headless browser against a stand-in gateway and need Edge or Chrome (`SCM_BROWSER` names another);
`zoom_render_check.py` serves the pages of results itself with made-up results and drags zoom rectangles over their
plots in the same headless browser."""),
])

edit("frontend/README.md", [
    ("""of orientation or colour map, that the scope's actions and the views reach the gateway, that each trigger type and
source kind shows only its own fields and sends them, that the measurement tables fill, and that the folded boxes
state what is in force. No browser is used.
""",
     """of orientation or colour map, that the scope's actions and the views reach the gateway, that each trigger type and
source kind shows only its own fields and sends them, that the measurement tables fill, and that the folded boxes
state what is in force. No browser is used.

```powershell
node frontend\\checks\\zoom_logic_check.js
```

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\zoom_render_check.py
```

check the zoom of the plots (interfaces.md, Section 9.8). The first runs `plot.js` in Node against stand-ins: the
conversions between pixels and values, the four rules of the rectangle, equal scales, the shared x, Undo, Home,
Escape, the buttons alone and shared, the click after a rectangle and the grids of any range. The second starts no
engine or gateway: it serves the pages itself, opens them in a headless Microsoft Edge with a fresh temporary profile,
gives the FRA, Filters, Impedance, Calibration and Sweeps pages and the generator's filter editor made-up results,
drags rectangles over their plots with the mouse, checks each view against its rectangle within 1 px, and saves
screenshots (in a new temporary folder, or `--out`).
"""),
])
