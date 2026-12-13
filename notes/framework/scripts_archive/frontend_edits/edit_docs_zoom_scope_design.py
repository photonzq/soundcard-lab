"""interfaces.md Section 9.8: the design of the zoom on the main page's scope and spectrum, with the user's two choices of
2026-12-13 (more points asked for while the scope's time is zoomed; persistence sharp in level, cropped in time).
Usage: python edit_docs_zoom_scope_design.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    assert n == 1, f"{n} matches for: {old[:80]!r}"
    s = s.replace(old, new)


sub("""or the generator page's preview, which keep their scale controls (Section 9.2) and their streams. The user has since
asked (2026-12-13) for the scope and the spectrum to have the zoom too, next; how it meets their scale controls,
cursors and trigger is to be written here before they are built:""",
    """or the generator page's preview, which keep their scale controls (Section 9.2) and their streams. The user has since
asked (2026-12-13) for the scope and the spectrum to have the zoom too; how it meets their scale controls, cursors and
trigger is in "The scope and the spectrum" below. The spectrogram and the generator's preview keep their scale controls
alone:""")

sub("""**A second y axis.** The Meters trend can show a second unit on a right-hand axis.""",
    """**The scope and the spectrum.** Each zooms on its own, its buttons in its heading before its scale controls. A zoom is
a view of what the plot receives: Time span, the trigger and its position, the Vertical range, the FFT and the
frequency lists stay as set, and a scale control pressed (Time span or Vertical range with their "-", "+" and Auto,
the lists From and To, the axis's kind, the spectrum's Top and Bottom) drops the view of its axis, as another unit
drops the y view. The scope's home is the time from the trigger over the span and the Vertical range (or Auto's); its
x is not a time that streams: it counts from each trace's trigger, so a view holds as traces come. The spectrum's
home is its frequency axis (logarithmic or linear) and its Top and Bottom.

- *The scope's detail.* The gateway sends a trace reduced to the plot's width (`pixels`, Section 8: above two values
  per pixel as minimum-maximum pairs), which a stretched view would show as coarse steps. As the user chose, while x is
  zoomed the page asks for the plot's width in device pixels times the span over the view's width, at most the trace's
  own samples and 32768, so that the part shown keeps a point or a pair per pixel; Home asks for the width again. The
  frames sent grow with the zoom, which a slow link feels.
- *The scope's persistence.* As the user chose, a y view is sent to the engine as the picture's level range, so that the
  picture stays sharp in level, and an x view crops the picture to the time shown and stretches it, coarser in time; the
  picture's width stays the plot's. A picture of the earlier range is not drawn once the range changes (its settings'
  number, Section 24.4), so the plot shows no picture until the engine's next one.
- *Cursors and the trigger.* The crosshairs' readouts and the trigger's level lines, with their handles and the edge
  markers of levels outside the view, follow the axes as drawn (`scopeMap`, `specMap`), so a level can be dragged on a
  zoomed scope; the drag does not start while Zoom is on.
- *The mark.* The mini legend takes the plot area's top left, so "zoomed" sits just right of it (plotLegend records
  its right edge).
- *The spectrum's drawing.* The traces, the octave bands (computed as at home and drawn in the view) and the band
  power's shading are drawn over the view's frequencies, the grid from `zoomFrequencyGrid`.

**A second y axis.** The Meters trend can show a second unit on a right-hand axis.""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md edited;", "CRLF" if crlf else "LF")
