"""interfaces.md Section 9.8: the user's four decisions (buttons in every plot's heading, shared x, Zoom off after each
rectangle, result plots first)."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


rep("""rectangle dragged over the plot into the new view, and an Undo and a Home button. This section is the design; the code
follows it.""", """rectangle dragged over the plot into the new view, and an Undo and a Home button. This section is the design; the code
follows it. The user decided the four choices it left open: the buttons sit in every plot's heading, plots stacked
over one axis share their x zoom, Zoom turns off after each rectangle, and the plots of results come first, the plots
that stream after them.""")
rep("""Escape during a drag drops the rectangle; Escape otherwise, or Zoom pressed again, turns Zoom off. Zoom stays on after
a rectangle, so that one can zoom in step by step. The secondary button is left to the browser.""",
    """Zoom turns off once a rectangle has been taken (rules 1 to 3), so that each press of the magnifier gives one zoom
and the plot's own gestures return at once; to zoom further, press it again. Escape during a drag drops the rectangle
and turns Zoom off, as does Zoom pressed again before a drag; a click (rule 4) leaves it on. The secondary button is
left to the browser.""")
rep("""dragging that a plot already has, the FRA impulse gate's edges, is suspended while Zoom is on and returns when it is
off.""", """dragging that a plot already has, the FRA impulse gate's edges, is suspended while Zoom is on and returns with the
rectangle that turns it off.""")
rep("""`frontend/checks/zoom_logic_check.js`, covers the pixel-to-value conversions on both kinds of axis, the four rules of
the rectangle, the equal scales, the shared x, Undo, Home and the dropping of a view.""",
    """`frontend/checks/zoom_logic_check.js`, covers the pixel-to-value conversions on both kinds of axis, the four rules of
the rectangle, Zoom turning off after a rectangle, the equal scales, the shared x, Undo, Home and the dropping of a
view.""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("interfaces.md Section 9.8: the user's decisions written in")
