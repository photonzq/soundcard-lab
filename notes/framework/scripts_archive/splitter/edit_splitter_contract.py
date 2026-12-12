"""interfaces.md, Section 9.5: the movable separators between the plots and the side bars. Run from the repository's
root."""
from pathlib import Path
P = Path("notes/framework/interfaces.md")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
ANCHOR = "## 10. Results computed by the engine: the results mapping"
SECTION = '''### 9.5 A movable separator between the plots and each side bar

Every page lays out its plots and its side bars in one row, the side bars at fixed widths (320 px, the Impedance
page's calibration 470 px). The user asked for the boundary to be movable, provided it costs no performance;
`splitter.js`, loaded on every page before `header.js`, puts a separator between the plots and each side bar of the
row (the FRA, Impedance, Files and Sweeps pages have one on the left; the Sweeps page one on each side; the Generator
page none).

1. **No cost while dragging.** While the separator is dragged only a guide line, 2 px in the accent colour, moves; the
   side bar takes its new width once, when the button is released, so the plots are laid out and drawn again once, as
   after a change of the window's size, and the main page sends the scope's width once.
2. **The width kept.** The width chosen is kept per page and side bar in the browser's storage
   (`scm-ui:<page>:side-width-<n>`, beside the folding boxes of `header.js`). A double click on the separator, or Home
   while it has the keyboard's focus, gives the side bar its usual width again; the arrow keys move the separator by
   16 px.
3. **Limits.** A side bar keeps at least 80 % of its usual width, since its forms are laid out for it, and the plots
   at least 400 px; a side bar takes at most 60 % of the row. A width kept from a wider window is held within the
   limits of the window as it is, and the width chosen comes back when the window does.
4. **A narrow window.** Where a page stacks its side bar above the plots (the FRA and Sweeps pages below 720 px, the
   Impedance page below 1100 px), the separator hides and the side bar takes the page's own width.
5. **Its look.** The separator lies in the 6 px gap of the row, shows the resize cursor, and a 2 px line in the accent
   colour while it is hovered or has the focus; it has the role `separator` and its width as `aria-valuenow`.

`splitter_check.py` (`scripts_archive/splitter`) checks it in a headless Edge with the pages served from disk.

'''
assert s.count(ANCHOR) == 1
s = s.replace(ANCHOR, SECTION + ANCHOR)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
