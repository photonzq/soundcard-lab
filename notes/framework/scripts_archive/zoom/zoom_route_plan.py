"""Plan Section 99.17 (design): the zoom window at a route of its own, /zoom, opened by links instead of buttons, kept
out of the header's links, its kept settings carried over from the old address; the open choice of what a plain click
on the link does, as cases. Inserted before Section 100; text only. Run from the repository's root."""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
NEXT = "## 100. Amplitude modulation can follow any source;"

TEXT = r"""### 99.17 The zoom window at a route of its own, opened by links (design)

The zoom window has a connection of its own to the gateway and takes nothing from another page: its traces and rows
come only to the view `zoom`, and it works with the main page closed (interfaces.md, Section 40.5). Unlike the X–Y and
3D waterfall windows, which the main page feeds and which close with it (Sections 76.1 and 80.7), it needs no opener.
The user asked that it therefore be a page the gateway serves at an address of its own, which can be opened directly
(typed, bookmarked, from another device), still not among the header's links, and that the main page and the Lock-in
page open it with links instead of buttons. The 3D waterfall stays fed by the main page, since passing its rows on
saves the gateway sending them twice.

**What changes.** The gateway serves `frontend/web/zoomspectrum.html` at `/zoom`, as it serves the other pages at their
routes; `/static/zoomspectrum.html` stays served as every file of `frontend/web` is, so that an address kept from before
still opens. The main page's spectrum heading has a link Zoom to `/zoom` and the Lock-in page a link Zoom spectrum to
`/zoom?demod=J`, its address kept up to date with the demodulator selected; both name the window `scm-zoom`, so that a
second click shows the same window. The window keeps its controls' values in the browser under its address
(`header.js`, "scm-ui:" with the path), so a window at `/zoom` would start without the values kept under
`/static/zoomspectrum.html`: once, where `/zoom` has none, it takes those, the folded plots included.

**What a plain click on a link does is open.** A link offers what a button cannot: a middle click or Ctrl and a click
opens it in a new tab, its address can be copied, and it can be bookmarked. Two ways are open for the plain click:

1. *A plain link.* The click opens `/zoom` in the browser's window or tab named `scm-zoom`, as the header's links open
   each page in a window of its own; in most browsers that is a tab, of the size the browser gives, not the window of
   1200 by 820 pixels opened today. No script is needed.
2. *A link that opens the window as today.* The same link, but a plain click (the left button, no modifier key) opens
   the window of 1200 by 820 pixels named `scm-zoom`, as the buttons do now, and the link's other uses stay: a middle
   click, Ctrl or Shift and a click, the address copied, a bookmark.

The first is the plainer and behaves as every other page's link; the second keeps the window's size and place beside
the main page, which the zoom's plots and side panels were laid out for.
"""


def main():
    text = PLAN.read_text(encoding="utf-8")
    if "### 99.17 " in text:
        sys.exit("Section 99.17 exists already")
    if text.count(NEXT) != 1:
        sys.exit("anchor for Section 100 not found once")
    i = text.index(NEXT)
    text = text[:i] + TEXT + "\n" + text[i:]
    PLAN.write_text(text, encoding="utf-8", newline="\n")
    print("Section 99.17 written")


if __name__ == "__main__":
    main()
