"""The notes for the 3D window's two faults (the user's report): plan Section 80.8, inserted before Section 81 (the
slices past the front and the repaint every N slices, Eq. 369 with the render check's geometry; the status line of a
window without a connection), and interfaces.md (Section 8.3's status line, Section 35.4's drawing). With --plan-only
or --interfaces-only one file alone. Keeps the files' line ends; refuses to run twice. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ".")
only = {a for a in sys.argv[1:] if a.startswith("--")}

SECTION = r"""
### 80.8 The slices past the front sink out of the picture; the window's status line

The user reported two faults in the 3D window: the pile of slices at the bottom left now and then jumped back
("retracted") instead of moving on, and the header's status line said it was connecting while the window worked.

**The pile at the bottom left.** A new slice shifts the picture one step toward the front, $(-\Delta x, \Delta y)$
(Section 80.3, design B). The slice that was at the front, place $N - 1$, goes to place $N$, past the front: its
baseline lies $\Delta y$ below the picture's last row, but its curve, up to $h_s$ above the baseline, still shows. With
every new slice it sinks one more step, so the slices past the front make a pile at the bottom left that moves down
and to the left. The window repainted every slice once every $N$ new slices, and that repaint drew only the stack's
$N$ slices, so the whole pile vanished at once and then grew again: the periodic jump. The $j$-th place past the front,
$k = N - 1 + j$, still shows while its top lies above the picture's last row and its right end right of its left edge,
$j\,\Delta y < h_s + w$ and $j\,\Delta x < M_w$, with $w$ the line's width in device pixels, so the places that show
past the front number

$$j_\mathrm{max} = \min\!\left(\left\lceil \frac{h_s + w}{\Delta y} \right\rceil,\ \left\lceil \frac{M_w}{\Delta x} \right\rceil\right). \tag{369}$$

In the render check's geometry of Section 80.7 ($H = 747$, $h_s = 411$, $\Delta y = \Delta x = 5$, $M_w = 613$,
$N = 60$, $w = 1$), Eq. (369) gives
$j_\mathrm{max} = \min(\lceil 412/5 \rceil, \lceil 613/5 \rceil) = \min(\lceil 82.4 \rceil, \lceil 122.6 \rceil) = 83$:
a slice past the front shows for 83 more slices, so at each repaint, every 60 slices, up to 59 slices still showing
vanished. The window now keeps the stack's slices and the $j_\mathrm{max}$ past
its front (`spill`, `keepCount` in `waterfall.js`; 143 here, 0.59 MB for 1025 bins), the repaint draws them where the
shift has them, and the repaint every $N$ slices, whose only purpose was to clear them, is gone. The pile now moves all
the way out of the picture, and the repaints that remain (a change of the settings, the size or the context, and 1 s
after the slices stop) show it where it was. A stack rebuilt from the main page's kept rows (a window just opened, or a
new count of slices) starts without a pile, which then builds as slices come.

**The status line.** The header writes no status of its own: a page's script writes it through `ScmHeader` from the
states of the page's own connection, and the line keeps its first text, "connecting to the gateway", until then. The 3D
window and the X–Y window have no connection of their own (their data come from the main page), and the header's own
connection carried the states without writing the line, so it said "connecting to the gateway" for good. Such a window
now says so (`globalThis.scmStatusFromHeader`, set by `waterfall.js` and `xy.js`), and the header writes the line from
its own connection's states, and "the gateway is not reachable; retrying" when that connection closes
(`interfaces.md`, Section 8.3).

The user asked for no tests on the Windows machine for now, so nothing was run: the checks were changed to the new
behaviour by reading (`header_check.js`: a window without a connection; `waterfall_page_check.js`: the places past the
front, by Eq. 369, the 20th new slice shifted in, the slices kept and the repaints' counts;
`waterfall_render_check.py`: without the old counter), and they and a look at the window remain to be run.
"""

STATUS_OLD = """   and the page's own words about its
   connection: "connecting to the gateway", in the plain colour, until the first state, "the gateway is not reachable;
   retrying" while its WebSocket is closed, "the gateway is not reachable; the last change was not sent" when a change
   could not be sent."""
STATUS_NEW = """   and the page's own words about its
   connection: "connecting to the gateway", in the plain colour, until the first state, "the gateway is not reachable;
   retrying" while its WebSocket is closed, "the gateway is not reachable; the last change was not sent" when a change
   could not be sent. A window without a connection of its own (the 3D waterfall's and the X–Y window's, whose data
   come from the main page) sets `globalThis.scmStatusFromHeader` before `header.js` runs, and the header then writes
   the line from its own connection's states, and "the gateway is not reachable; retrying" when that connection closes
   (plan Section 80.8)."""
DRAW_OLD = """its fill after it. Every slice is drawn again, back to front with `source-over`, after a change of the settings, of the
plot's size or of the context, after $n$ slices added by the shift, and once when no slice has come for 1 s."""
DRAW_NEW = """its fill after it. The slices past the front sink on with each new slice until they leave the picture; the window keeps
them, as many places as still show by the plan's Eq. (369) (`spill`), and a repaint draws them where the shift has them
(plan Section 80.8). Every slice is drawn again, back to front with `source-over`, after a change of the settings, of the
plot's size or of the context, and once when no slice has come for 1 s."""


def edit(rel, fn):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


def plan(s):
    if "\n### 80.8 " in s:
        sys.exit("80.8 exists already")
    a = "\n## 81. "
    if s.count(a) != 1:
        sys.exit("Section 81 not found once")
    i = s.index(a)
    return s[:i].rstrip("\n") + "\n" + SECTION + s[i:]


def interfaces(s):
    for a, b in [(STATUS_OLD, STATUS_NEW), (DRAW_OLD, DRAW_NEW)]:
        if s.count(a) != 1:
            sys.exit("not found once: " + a[:60])
        s = s.replace(a, b)
    return s


if "--interfaces-only" not in only:
    edit("notes/framework/framework_plan.md", plan)
if "--plan-only" not in only:
    edit("notes/framework/interfaces.md", interfaces)
