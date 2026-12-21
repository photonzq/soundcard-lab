"""interfaces.md for the zoom window at the route /zoom (plan Sections 99.17 and 99.18): Section 40's first sentence
names the window's address, Section 40.5's paragraph Opening describes the route, the two links and their click and the
values carried over from the old address, Section 8's list of routes names /zoom, and Section 40.6 lists
zoom_route_live_check.py and the page checks' part. Anchored edits; each anchor must occur once. Run from the
repository's root on the commit before the change."""
from pathlib import Path

P = Path("notes/framework/interfaces.md")

EDITS = [
    ("The window `/static/zoomspectrum.html` shows it,",
     "The window at `/zoom` (the page `zoomspectrum.html`) shows it,"),
    ("**Opening.** The main page's spectrum heading has Zoom (`spec-zoom`), which opens `/static/zoomspectrum.html` in the\n"
     "window named `scm-zoom` with the features `popup,width=1200,height=820`; the Lock-in page's demodulator panel has Zoom\n"
     "spectrum (`li-zoom`), on a row of its own, which opens `/static/zoomspectrum.html?demod=J` in the same window with\n"
     "demodulator J (from 0) chosen; the address's demodulator wins over the one kept in the browser.",
     "**Opening.** The gateway serves the window's page at `/zoom` (plan Section 99.17), as it serves the other pages at\n"
     "their routes, and still at `/static/zoomspectrum.html` as every file of `frontend/web`; it is not among the header's\n"
     "links. The main page's spectrum heading has the link Zoom (`spec-zoom`, `href` `/zoom`) and the Lock-in page's\n"
     "demodulator panel, on a row of its own, the link Zoom spectrum (`li-zoom`, `href` `/zoom?demod=J`, its address set\n"
     "to the demodulator selected, J from 0), both with the target `scm-zoom`. A plain left click on either opens the\n"
     "address in the window named `scm-zoom` with the features `popup,width=1200,height=820`, as the buttons did before;\n"
     "a middle click, Ctrl, Shift, Alt or Meta and a click, the address copied and a bookmark use the link as a link, and\n"
     "where the browser refuses the pop-up the click follows the link. The address's demodulator wins over the one kept\n"
     "in the browser. The window keeps its values in the browser under its address (Section 8.3, `scm-ui:/zoom:…`); once,\n"
     "where `/zoom` has none, it takes those kept under `/static/zoomspectrum.html`, the folded plots and the units\n"
     "included."),
    ("the impedance page at `/impedance` (Section 13.1), the accent\ncolours at",
     "the impedance page at `/impedance` (Section 13.1), the zoom spectrum window at `/zoom` (Section 40.5),\n"
     "the accent colours at"),
    ("- `frontend/checks/zoomspectrum_render_check.py`: the window in a headless Edge without a gateway,",
     "- `frontend/checks/zoom_route_live_check.py`: a gateway of its own, without an engine, serves the window's page at\n"
     "  `/zoom`, with a demodulator in the address and at `/static/zoomspectrum.html`, byte for byte, and not at `/zoomx`;\n"
     "  `page_logic_check.js` and `lockin_units_check.js` check the two links (a plain click's pop-up, a Ctrl and a click\n"
     "  left to the browser, the Lock-in link's address following the demodulator), and `zoomspectrum_page_check.js` the\n"
     "  values carried over from the old address.\n"
     "- `frontend/checks/zoomspectrum_render_check.py`: the window in a headless Edge without a gateway,"),
]


def main():
    s = P.read_text(encoding="utf-8")
    for old, new in EDITS:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    P.write_text(s, encoding="utf-8", newline="\n")
    print("interfaces.md patched")


if __name__ == "__main__":
    main()
