"""plot.js (interfaces.md, Section 9.8): the zoom section gets an end marker, so that lockin.js can hold the same text
(the user's choice: lockin.js keeps its own copy, and zoom_logic_check.js runs its checks on both copies and checks that
they are the same); the grids of zoomed frequency axes, which need logFrequencyLabel of plot.js, stay after the marker.
zoomButtons() also goes before the first single scale control (.scale) of a heading without a .scales group (the
lock-in's strip chart).
Usage: python edit_plot_zoom_section.py <path to frontend/web/plot.js>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    assert n == 1, f"{n} matches for: {old[:80]!r}"
    s = s.replace(old, new)


sub("""        const before = head.querySelector(":scope > .scales") || head.querySelector(":scope > .caption");""",
    """        const before = head.querySelector(":scope > .scales") || head.querySelector(":scope > .scale") ||
            head.querySelector(":scope > .caption");""")
sub("""// its window buttons (.caption). Returns what it was given.""",
    """// else its first single scale control (.scale), else its window buttons (.caption). Returns what it was given.""")
sub("""// (the .plot-head beside the canvas, else that of the .panel holding it), before its scale controls (.scales) or else""",
    """// (the .plot-head beside the canvas, else that of the .panel holding it), before its scale controls (.scales), or""")
sub("""        for (const m of multiples) {
            const v = m * Math.pow(10, e);
            if (v >= a * (1 - 1e-9) && v <= b * (1 + 1e-9)) out.push(v);
        }
    return out;
}

// The grid of a zoomed frequency axis over `range` (Hz)""",
    """        for (const m of multiples) {
            const v = m * Math.pow(10, e);
            if (v >= a * (1 - 1e-9) && v <= b * (1 + 1e-9)) out.push(v);
        }
    return out;
}
// ---- end of zooming a plot: the section from its heading to here is also in lockin.js, the same text (the user's
// choice; frontend/checks/zoom_logic_check.js checks both copies) ------------------------------------------------------

// The grid of a zoomed frequency axis over `range` (Hz)""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("plot.js edited;", "CRLF" if crlf else "LF")
