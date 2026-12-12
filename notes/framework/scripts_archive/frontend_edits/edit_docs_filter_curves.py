"""../../interfaces.md, Sections 25.5 and 25.6: the applied filter's small magnitude curve in each filter box of the
Generator page's block diagram, how the page asks for it (a preview of the applied blocks, one slot at a time while the
editor is shut), that it never moves or widens anything, and the checks that hold it to that. Each anchor must occur
exactly once; the file's line endings are kept. Run once:  python edit_docs_filter_curves.py
"""
from pathlib import Path

DOC = Path(__file__).resolve().parents[2] / "interfaces.md"

EDITS = [
    ("ellipsis where the box is too narrow, and the box always has a title: the gateway's full summary (with \"(not "
     "loaded)\"),\nor what the box says.",
     "ellipsis where the box is too narrow, and the box always has a title: the gateway's full summary (with \"(not "
     "loaded)\"),\nor what the box says. At its right end a box with an active filter draws the applied filter's "
     "magnitude, small and\nwithout axes: 48 × 36 px, three times the limiter's symbol, the frequency on a log axis "
     "over the preview's span (10 Hz\nto 0.45 $f_s$) and the level from +12 dB at the top to −60 dB at the bottom, "
     "clipped. Each pixel column holds the\nlowest and the highest level of the points it covers, so that a notch "
     "narrower than a pixel shows, and the curve is\ndimmed while the engine does not have the filter. The page asks "
     "for the curve as a `genfilter` preview of the applied\nblocks (Section 25.4) and keeps an answer only when its "
     "summary is the applied filter's. The gateway keeps one waiting\npreview per page, so the page asks for one slot "
     "at a time and only while the editor is shut; with the editor open, its\nslot's curve comes from the editor's own "
     "preview once that shows the applied blocks. An answer that misses, or does\nnot come within 3 s, is asked for "
     "once more, and after a second miss the box stays without a curve. The box keeps the\ncurve's room from the moment "
     "the filter is applied, and its text gives way to it with its ellipsis; the curve has a\nfixed size, clips what it "
     "draws and lies outside the box's flow, and every point of its line lies 1 px inside its\nedges whatever an answer "
     "holds, so that it never moves or widens the box, the diagram or anything beside it."),
    ("the gain sent at once, a row shown for a channel the input stream has or for playing, Add) and\n"
     "`generator_render_check.py` (the same in a headless Edge with a fresh profile).",
     "the gain sent at once, a row shown for a channel the input stream has or for playing, Add) and\n"
     "`generator_render_check.py` (the same in a headless Edge with a fresh profile). The boxes' curves:\n"
     "`generator_page_check.js` (one preview asked for at a time, of the applied blocks; the room kept for an active "
     "filter\nonly; dimmed when not loaded; the line inside 48 × 36 px, a null level at the bottom and a +6 dB peak "
     "where the scale\nputs it; an answer with another summary not drawn and asked for once more, then no more; the "
     "editor's preview taken\nwhile it is open; hostile answers, with zero, negative, NaN, infinite and text "
     "frequencies and levels, a falling grid,\nlists of unequal length and 100 000 points, all drawn inside, and no "
     "line from fewer than two frequencies), and\n`generator_render_check.py` (three filters' curves drawn in a real "
     "page from the stand-in's SciPy previews, each\n48 × 36 px inside its box and right of its text; every element of "
     "the diagram's panel and the plots, the boxes' text\nlines but for their width, where it is without the curves; a "
     "line drawn far outside its box clipped, with nothing\nresized or scrolled)."),
]


def main():
    raw = DOC.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace(nl, "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"anchor found {text.count(old)} times: {old[:60]!r}")
        text = text.replace(old, new, 1)
    DOC.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("Sections 25.5 and 25.6 written;", "CRLF" if nl == "\r\n" else "LF")


if __name__ == "__main__":
    main()
