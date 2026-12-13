"""interfaces.md: Section 9.8, zooming a plot (the design, before the code)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")

SECTION = r"""### 9.8 Zooming a plot

The user asked for a way to zoom the plots, the ones that hold a result above all (a frequency response, a filter's
response, an impedance) rather than the live scope and spectrum: a magnifier button that, while it is on, turns a
rectangle dragged over the plot into the new view, and an Undo and a Home button. This section is the design; the code
follows it.

**Which plots.** Every plot drawn with `Plot` (`plot.js`) that is not the main page's scope, spectrum or spectrogram
or the generator page's preview, which keep their scale controls (Section 9.2) and their streams:

| Page | Plots | x axis | Shared x |
|---|---|---|---|
| FRA | magnitude, phase, group delay, coherence, SNR, distortion | log frequency | yes |
| FRA | impulse response; room decay | time; time | no |
| FRA | Nyquist or Nichols | equal scales (Nyquist); phase (Nichols) | no |
| Impedance | \|Z\|, phase, primary, secondary | log frequency | yes |
| Impedance | Nyquist; strip chart | equal scales; time (streams) | no |
| Filters | magnitude, phase, group delay | log frequency | yes |
| Filters | impulse, step | time | yes |
| Generator filter editor | magnitude, phase, group delay | log frequency | yes |
| Generator filter editor | pole-zero map | equal scales | no |
| Calibration | response, phase | log frequency | yes |
| Sweeps | one plot per quantity | the swept quantity | yes |
| Main page | correlation; spectrogram's row and bin slices | lag; frequency; time | no |
| Meters | trend (streams); histogram | time; value | no |
| Lock-in | strip chart (streams); X-Y; phasor | time; equal scales; equal scales | no |

**The buttons.** At the right of the plot's heading, before its scale controls and window buttons, three buttons of
the browser's own kind showing glyphs of the icon font (Section 9): Zoom, the magnifier U+E71E; Undo, U+E7A7; Home,
U+E80F. All three code points are in Segoe Fluent Icons and Segoe MDL2 Assets alike (checked by drawing them from both
fonts on Windows 11); the fallback font `SCM Icons` gains the three, with outlines from Fluent UI System Icons, by
`frontend/tools/make_icon_font.py`, and its `unicode-range` lists them. Zoom is a toggle (`aria-pressed`) and shows its
state as a pressed button does; Undo is greyed while there is no step to undo, Home while the plot shows its own range.
Each has a title and an `aria-label`: "Zoom: drag a rectangle over the plot", "Undo the last zoom", "Show the whole
range". On a narrow plot they move below the title with the scale controls (Section 9.2).

**The view.** A page draws a plot over a range it works out itself, from its settings, Auto and the data: the plot's
home range. While a plot is zoomed it is drawn over a view instead: for each axis the lowest and highest value shown,
in the axis's base units (Section 9.2), or "follow home" for an axis that is not zoomed. Each draw, the page hands the
plot its home range and the kind of each axis (linear, logarithmic, or equal scales for both) and draws over what the
plot returns, working out its grid and tick labels from that range rather than from its own; this is the one change
every page's drawing needs. The zoom keeps nothing in pixels, so a resize, a new pixel ratio or another unit prefix
keeps the view.

**Pixels to values.** With the plot area $w$ by $h$ pixels and an axis from $a$ to $b$, the value at the pixel $p$ from
the area's left (for y, from its bottom) is

$$v = a + \frac{p}{w}\,(b - a)$$

on a linear axis, and on a logarithmic axis, where both ends are positive,

$$v = a \left(\frac{b}{a}\right)^{p/w}.$$

The y axis counts pixels from the top, so $p = h - p_\mathrm{top}$ there.

**The rectangle.** While Zoom is on, the pointer is a crosshair over the plot area, and pressing the main button in it
starts a rectangle that follows the pointer, clipped to the area and drawn as a 1 px outline in the accent fill colour
(Section 9) without a fill, in an element laid over the canvas so that the plot is not drawn again while it moves.
Releasing the button decides, with $\Delta x$ and $\Delta y$ the rectangle's width and height in pixels:

1. $\Delta x \ge 5$ and $\Delta y \ge 5$: both axes take the rectangle's ranges.
2. $\Delta x \ge 5$, $\Delta y < 5$: the x axis alone takes its range; y keeps what it showed.
3. $\Delta x < 5$, $\Delta y \ge 5$: the y axis alone.
4. Both below 5 px: a click; nothing changes.

Escape during a drag drops the rectangle; Escape otherwise, or Zoom pressed again, turns Zoom off. Zoom stays on after
a rectangle, so that one can zoom in step by step. The secondary button is left to the browser. A view narrower than a
millionth of the home range on an axis is not taken, so that a slip of the hand cannot collapse an axis.

**Equal scales.** On a plot whose two axes must keep one scale (Nyquist, the pole-zero map, the lock-in's X-Y and
phasor), the rectangle's shorter side, in values per pixel, is widened about the rectangle's centre until both axes
have the same values per pixel, and rules 2 and 3 become a zoom of both axes about the rectangle's centre.

**Shared x axes.** Plots of one page marked "yes" above show the same quantity on x over the same home range, one
under another. A zoom of x in one of them gives all of them that x view; y is zoomed only in the plot where the
rectangle was drawn. Such plots keep one list of steps between them.

**Undo and Home.** Every rectangle taken is one step: the list keeps the views from before it, x of the plots that
share it and y of the plot it was drawn in. Undo goes back one step, whichever of the sharing plots it was taken in.
Home empties the list and draws every plot of the group over its home range again. A reloaded page starts at home:
views are not stored.

**New data and new settings.** A view stays while the values change: a new measurement, a filter being edited, more
points of a sweep, so that a zoomed detail can be watched as it changes. It is dropped, for that axis, when what the
axis shows changes: another quantity or unit system (the impedance's primary from resistance to inductance, the Units
list, a delay that is now a phase), a scale control of that axis pressed (Section 9.2), or the FRA page's Full record
switched. A plot whose x axis streams (a strip chart, the meters' trend) stops following time while x is zoomed, and
follows it again at Home; a y zoom alone keeps it following.

**Zoomed, not whole.** A plot drawn over a view shows "zoomed" at the top right of its area in the secondary text
colour, as a held plot shows "held" (usability review 6.8), so that part of a range is not taken for all of it.

**Other gestures on the plots.** The cursor readouts that follow the pointer keep working while Zoom is on. The
dragging that a plot already has, the FRA impulse gate's edges, is suspended while Zoom is on and returns when it is
off.

**Code.** A class `Zoom` in `plot.js`, made by `new Zoom(plot, {x, y, equal, group, onChange})`: `view(home)` gives the
range to draw, `reset(axis)` drops an axis's view, `undo()` and `home()` act on its group; `zoomButtons(prefix, zoom)`
wires the heading's buttons `<prefix>-zoom`, `<prefix>-undo` and `<prefix>-home`. `linearTicks(a, b, n)` and
`logTicks(a, b, pixels)` give the grid of any range, so that the pages work their grids out from the range they draw.
`lockin.js` does not load `plot.js` (Section 9.2), so it gets the same code or starts to load the file. A check,
`frontend/checks/zoom_logic_check.js`, covers the pixel-to-value conversions on both kinds of axis, the four rules of
the rectangle, the equal scales, the shared x, Undo, Home and the dropping of a view.

**Order of work.** `Zoom` and its check; then the plots of results (FRA, Filters, the generator's filter editor,
Impedance, Calibration, Sweeps); then the main page's correlation and slices, the histogram, and the plots that stream.

"""

anchor = "## 10. Results computed by the engine: the results mapping"
assert s.count(anchor) == 1
s = s.replace(anchor, SECTION + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md: Section 9.8 written")
