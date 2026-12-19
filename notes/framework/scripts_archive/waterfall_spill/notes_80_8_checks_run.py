"""Plan Section 80.8: the checks' run on the Linux machine (the user's word, 2026-12-19) in place of the paragraph that
said nothing had been run; the archive index's rows for the scripts of that run. Keeps the files' line ends.
Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")

OLD = """The user asked for no tests on the Windows machine for now, so nothing was run: the checks were changed to the new
behaviour by reading (`header_check.js`: a window without a connection; `waterfall_page_check.js`: the places past the
front, by Eq. 369, the 20th new slice shifted in, the slices kept and the repaints' counts;
`waterfall_render_check.py`: without the old counter), and they and a look at the window remain to be run.
"""
NEW = """The user asked for no tests on the Windows machine for now and then for a minimal set on the Linux machine, which
got Node.js for it: the three checks changed ran there on 34e43f57, the page files exported from the repository into a
scratch folder. `header_check.js` passed, the window without a connection included. `waterfall_page_check.js` first
did not load (a name of the new checks, `g20`, was declared again further down), and then three older counts of a
repaint failed that assumed it draws only the stack's $n$ slices: 25 gradients for 20, 50 for 40, and 15 fills for the
Z range's 7. A repaint now draws the stack and the slices past its front that the window holds; a slice after a break,
which is drawn in the marker colour without a gradient, had been too old to be drawn and now lay past the front. The
counts now come from the page's own geometry, and the check passes: 24 places past the front at its size, the 20th new
slice shifted in, 26 slices kept and 26 drawn again when the slices stop. `waterfall_render_check.py` ran in a headless
Chrome: with 71 slices held, the stack's 60 and 11 past its front (145 kept at most in its 908 by 770 picture, Eq. 369
giving 85), the picture the shift made and a full repaint of the same slices differ by more than 8 of 255 in 1 pixel of
383 191 painted, the largest difference 10 of 255, so a repaint no longer moves the pile. A full repaint of 145 slices
took 30.5 ms there against 1.24 ms for a slice added by the shift; it is no longer made every $N$ slices, only after a
change of the settings and 1 s after the slices stop. The window's picture was looked at: the stack full, its front
sinking to the bottom left, the fills of the slices past the front reaching down to their baselines below the picture.
"""

ROWS = """| `waterfall_spill/fix_waterfall_check_names.py` | waterfall_page_check.js: the new checks' names (g20 was declared twice, so node refused the file on the Linux machine). Argument: the repository root. | Historical |
| `waterfall_spill/fix_waterfall_check_counts.py` | waterfall_page_check.js: three repaint counts taken from the page's geometry (drawnNow, gradedNow: the slices drawn, those after a break without a gradient). Argument: the repository root. | Historical |
| `waterfall_spill/fix_render_check_spill.py` | waterfall_render_check.py: the slices kept after 30 rows more, and the shifted picture against a full repaint with slices past the front. Argument: the repository root. | Historical |
| `waterfall_spill/notes_80_8_checks_run.py` | Plan Section 80.8: the run on the Linux machine; these rows. Argument: the repository root. | Historical |
"""


def edit(rel, fn):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


def plan(s):
    if s.count(OLD) != 1:
        sys.exit("the paragraph was not found once")
    return s.replace(OLD, NEW)


def readme(s):
    a = "| `waterfall_spill/stage_own_hunks.py` |"
    i = s.index(a)
    j = s.index("\n", i) + 1
    if "fix_waterfall_check_names" in s:
        sys.exit("the rows are there already")
    return s[:j] + ROWS + s[j:]


edit("notes/framework/framework_plan.md", plan)
edit("notes/framework/scripts_archive/README.md", readme)
