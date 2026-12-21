"""Plan Sections 99.17 and 99.18: the user's choice for the zoom window's links (a plain click opens the window of
1200 by 820 pixels as before) appended to Section 99.17, and the route /zoom as built in a new Section 99.18 (the
gateway's route, the two links and their click, the values carried over from the old address, what stayed, the checks
on Windows and Linux and what was not tried). Inserted before Section 100; text only. Run from the repository's root."""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
NEXT = "## 100. Amplitude modulation can follow any source;"
END_9917 = """The first is the plainer and behaves as every other page's link; the second keeps the window's size and place beside
the main page, which the zoom's plots and side panels were laid out for.
"""

CHOICE = """
**The user's choice: the second.** A plain click opens the window of 1200 by 820 pixels as the buttons did, and the
link's other uses stay.
"""

TEXT = r"""### 99.18 The zoom window's route as built

**What was built** (interfaces.md, Sections 8 and 40.5). The gateway's zoom part registers the route `/zoom` in its
initialisation, before the server starts, as the other parts register theirs (`gateway/src/zoom.cpp`, `zoom_init`).
The route answers with `frontend/web/zoomspectrum.html` through the function that serves every page file, with its
ETag and `Cache-Control: no-cache`, so that a browser asks again and fetches a changed page. Its pattern ends with the
path (`/zoom$`): `/zoom?demod=3` reaches it, since the query is not part of the path, and `/zoomx` does not. The page's
scripts and styles keep their addresses under `/static/`, so that the page is the same at either address. The main
page's Zoom and the Lock-in page's Zoom spectrum are now links (`a` elements) in the places of the buttons, the first
in the spectrum heading's small text, the second alone on its row. A script on each page takes a click on its link: a
plain left click, without Ctrl, Shift, Alt or Meta, opens the link's address with `window.open` in the window
`scm-zoom` with the features of before (`popup,width=1200,height=820`), brings that window to the front and stops the
link; where the browser gives no window, as a pop-up blocker does, the script does nothing more and the link opens the
address in the window or tab named `scm-zoom`; every other click is left to the browser. The Lock-in page sets its
link's address, `/zoom?demod=J`, when it loads and whenever the demodulator selected changes. In the window, the keys
of the folded plots now follow the window's address, as those of `header.js`, `units.js` and `splitter.js` already
did. Before any of these reads a kept value, the window copies each value kept under `/static/zoomspectrum.html` to the
same name under its own address where that has none, so that a value set since at `/zoom` is not overwritten; the
script that copies runs first in `zoomspectrum.js`, which loads before `splitter.js` and `header.js` and attaches the
unit list itself. The engine is unchanged.

**What stays as it was.** The X–Y and 3D waterfall windows keep their addresses under `/static/` and their buttons,
since the main page feeds them (Section 99.17). The zoom window is not among the header's links.

**The checks.** The gateway's Windows build with MSVC at warning level 4, from the commit before the change with the
changed `zoom.cpp`, and its Linux build with gcc's `-Wall -Wextra` have no warnings; `gateway/checks/zoom_check`
passes 113 of 113 on Linux, as before the change. `frontend/checks/zoom_route_live_check.py` passes 10 of 10 on Windows:
a gateway of its own, without an engine, local only and without the mDNS announcement, on a free port, serves the
window's page at `/zoom`, at `/zoom?demod=3` and at `/static/zoomspectrum.html`, each byte for byte the page file, with
`no-cache` and an ETag, and answers `/zoomx` with 404. `zoomspectrum_page_check.js` passes 112 of 112: with the page
at `/zoom`, a value kept under the old address copied, a value `/zoom` already has left as it is, the old value kept,
and a folded plot kept under `/zoom`. `page_logic_check.js` (833 of 833) and `lockin_units_check.js` (398 of 398)
check the two links' markup and click: a plain click opens the address in `scm-zoom` with the features of before and
stops the link, a click with Ctrl is left to the browser, and the Lock-in link's address follows the demodulator.
`header_check.js` and `replies_check.js` pass.

**Not tried.** The links were not clicked in a browser: the page checks give a plain click and a click with Ctrl to a
stand-in for `window.open`, and neither the fall-back to the link where a browser refuses the pop-up nor a middle click
was checked. The window was not opened against a live engine, since the user's own program ran from the permanent
build.
"""


def main():
    text = PLAN.read_text(encoding="utf-8")
    if "### 99.18 " in text:
        sys.exit("Section 99.18 exists already")
    if text.count(END_9917) != 1 or text.count(NEXT) != 1:
        sys.exit("anchors not found once")
    i = text.index(END_9917) + len(END_9917)
    if not text[i:].lstrip("\n").startswith(NEXT):
        sys.exit("Section 99.17 does not end before Section 100")
    text = text[:i] + CHOICE + "\n" + TEXT + "\n" + text[text.index(NEXT):]
    PLAN.write_text(text, encoding="utf-8", newline="\n")
    print("Sections 99.17 (the choice) and 99.18 written")


if __name__ == "__main__":
    main()
