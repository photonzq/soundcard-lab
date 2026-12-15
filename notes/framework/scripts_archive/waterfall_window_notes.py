"""The notes of the 3D waterfall window (design B of framework_plan.md, Section 80, built): plan Section 80.7, what
was built and what it costs (Eq. 299, Table 181, Figure 209), Section 80.6's first sentence and Table 29's row on the
decay views; interfaces.md, the `views` row and Section 35, the window's contract; frontend/README.md, the window
among the main page's parts and its two checks among the checks. Every passage must match once and no new line of
prose may pass 120 characters, or nothing is written. Figure 209 is the screenshot waterfall_from_main_page.png of
frontend/checks/waterfall_render_check.py, copied to figures/framework_waterfall_window.png. Run from this folder."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "framework_plan.md"
CONTRACT = HERE.parent / "interfaces.md"
README = HERE.parents[2] / "frontend" / "README.md"

PLAN_PAIRS = [
    ("Table 180 lists the choices; none of them is made.",
     "Table 180 lists the choices; Section 80.7 gives those the user made when design B was built."),
    ("| To build | Windowed responses; Section 80 weighs how to draw them |",
     "| To build | Windowed responses; Section 80.7 built the waterfall's drawing, for the live spectrogram |"),
]

SECTION = r"""
### 80.7 Design B, built in a window of its own

The user asked for design B in a window of its own, as the X–Y window, and chose four things: the work in a separate
clone, merged into main when done; the slices from the spectrogram's rows (Section 80.5); the newest slice at the back,
as the SR785 runs; and both the fill and the colouring as switches in the window, filled and in the channel's colour
by default (Table 180's rows on the newest slice, on filled slices or lines, and on colour). The spectrogram's heading
on the main page has a button 3D, which opens `/static/waterfall.html` in a window of its own (Figure 209). The main
page posts the window every frame of spectrogram rows it receives, with the level offset, the unit and the frequency
axis it draws its spectrogram with, and while the window is open it asks for the rows even with the spectrogram
unticked. At the window's asking it also sends the slices the window wants from the rows it keeps, every $k$-th row
back from the newest, so that a window just opened, or one whose count of slices or rows per slice changes, starts
with a full stack. The contract is `interfaces.md`, Section 35.

The geometry is that of Eqs. (295) and (296) with two changes. The step takes the floor of the quotient instead of
rounding it, $\Delta y = \max(1, \lfloor (H - h_s)/(N - 1) \rfloor)$ with $h_s = \mathrm{round}(\eta H)$, so that the
back slice keeps its full height; and $\Delta x = \mathrm{round}(\Delta y \tan\varphi)$ is held to at most
$W/(2(N - 1))$, so that the front slice keeps half the width. In the render check's window of 1400 by 900 CSS pixels,
the plot area is 908 by 747 device pixels; with $N = 60$ at 45°, $h_s = \mathrm{round}(0.55 \times 747) = 411$,
$\Delta y = \lfloor 336/59 \rfloor = 5$, $\Delta x = \mathrm{round}(5 \tan 45°) = 5$, and the front slice spans
$908 - 59 \times 5 = 613$ columns. An angle that whole pixels cannot give is drawn at the nearest they can, and the
side panel names it: 30° on steps of 11 pixels gives
$\Delta x = \mathrm{round}(11 \tan 30°) = \mathrm{round}(6.35) = 6$, drawn at $\arctan(6/11) = 28.6°$.

A new slice costs the copy and its own line and fill, whatever $N$. Every slice is drawn again after a change of the
settings, of the plot's size or of the main page's units or axis; after $N$ slices added by the shift, since a slice
that has left the front still covers the stack until it has scrolled out (Section 80.3); and once when no slice has
come for a second, as the SR785 draws its records again when paused [H12, p. 2-30].

In the browser's own canvas, design B gives the picture that drawing every slice again gives.
`frontend/checks/waterfall_render_check.py` draws 40 slices in a headless Edge, adds one by the shift, and compares the
picture with a full repaint of the 41: of 322 566 pixels painted, none differs by more than 8 of 255 as shown, the
colours premultiplied by their opacity, and the largest difference is 6 of 255, at the anti-aliased edges of the lines
on the steepest peaks, where the two orders of compositing round differently. Read back without premultiplying, 113
pixels differ by more than 8 and a few by 255: pixels of opacity 1/255 in one picture and 0 in the other, whose
colours `getImageData` divides by their opacity (`scripts_archive/waterfall_diff_pixels.py` lists them). In Node,
`frontend/checks/waterfall_page_check.js` (76 checks) fails when the compositing operation, the order of the stroke and
the fill, or the direction of the copy is changed, one at a time.

Table 180's last row asked whether to measure before choosing. The render check also times the drawing, in the same
headless Edge without a graphics processor in which $c_v$ of Eq. (298) was measured (Table 181). A full repaint of 60
slices of 613 columns took 21.8 to 27.7 ms, against the lower bound of Section 80.4 for its lines,
$N M c_v = 60 \times 613 \times 0.425\ \mu\mathrm{s} = 15.6$ ms; the fills take the rest. A slice added by the shift
took 2.0 to 2.3 ms. Its own line and fill take about a sixtieth of a repaint, $21.8/60 = 0.36$ ms, so that the copy
of the picture's 678 276 pixels takes the rest, 1.7 to 1.9 ms. With a frame drawn for each slice, the window's cost at
$r$ slices a second is

$$C = r\,(t_\mathrm{slice} + t_\mathrm{frame}) \tag{299}$$

with $t_\mathrm{slice}$ the time to add a slice and $t_\mathrm{frame}$ the time to draw a frame, in ms, so that $C$ is
in ms of each second. For the render check's rows, 42.7 ms apart, $r = 1/0.0427 = 23.4$ slices a second. With the
first run's 2.11, 1.38 and 21.92 ms (Table 181), Eq. (299) gives design B $C = 23.4 \times (2.11 + 1.38) = 82$ ms of
each second; drawing every slice for each new one would cost $23.4 \times (21.92 + 1.38) = 545$ ms, more than half of
a processor.

*Table 181. What the 3D waterfall's drawing costs in a headless Edge without a graphics processor, a picture of 908 by
747 device pixels, $N = 60$ slices of $M = 613$ columns: three runs of `frontend/checks/waterfall_render_check.py`,
each time the mean over 200 slices, 50 frames or 10 repaints, each followed by `getImageData` of one pixel so that the
browser draws what was recorded; beside it the estimate of Section 80.4 with $c_v$ of Eq. (298).*

| Drawing | Measured, three runs (ms) | Estimate of Section 80.4 (ms) |
|---|---|---|
| A slice added by the shift (design B) | 2.11, 2.03, 2.28 | 0.26 for its line ($M c_v$); the copy not estimated |
| A frame drawn without a repaint: the floor, the picture copied into the plot, the labels | 1.38, 1.57, 1.57 | none |
| Every slice drawn again (design A), 60 slices | 21.92, 21.76, 27.72 | 15.6 for the lines ($N M c_v$) |

![Figure 209](figures/framework_waterfall_window.png)

*Figure 209. The 3D waterfall window opened by the main page's 3D button, at the 1100 by 700 pixels the button asks
for, with 60 slices of made-up rows (three resonances that decay and start again every 80 rows over a falling floor)
in its default look: filled, in input 1's colour, the newest slice at the back. Screenshot from
`frontend/checks/waterfall_render_check.py` in a headless Edge, without an engine or a gateway.*
"""

CONTRACT_PAIRS = [
    ("and for `xy_persist`, the window's picture, while the window's persistence is on (Section 33.5) |",
     "and for `xy_persist`, the window's picture, while the window's persistence is on (Section 33.5). While the 3D "
     "waterfall window is open the main page asks for `spectrogram` with the spectrogram unticked too (Section 35.3) |"),
]

CONTRACT_SECTION = r"""## 35. The 3D waterfall window and the main page

The 3D waterfall runs in a browser window of its own, fed by the main page (plan, Section 80.7). It needs no route and
no message of the gateway: the gateway serves `/static/waterfall.html` as it serves every file of `frontend/web`, and
the two pages talk with `window.postMessage`.

### 35.1 Opening the window

The spectrogram's heading on the main page has a button 3D (`sg-3d`), which opens `/static/waterfall.html` in the
window named `scm-waterfall` with the features `popup,width=1100,height=700`; a second press loads the page again in
that window and brings it forward. The window's header is every page's (Section 8.3), its links open the other pages
in their own windows, and the width leaves the header its 848 px (Section 33.1).

### 35.2 The messages

Both pages post at their own origin (`location.origin`) and ignore a message from another origin or one that is not
an object.

| Message | From, to | When | Fields |
|---|---|---|---|
| `scm-wf-hello` | The window to the main page (`window.opener`) | Once a second from when the window has loaded, and soon after slices are wanted | `seq`, `slices`, `every` (below) |
| `scm-wf-bye` | The window to the main page | When the window closes or loads again (`pagehide`) | None |
| `scm-wf-rows` | The main page to the window | With every frame of spectrogram rows while the window counts as open (`history` false), and as the answer to a hello whose `slices` is above zero while rows are kept (`history` true) | Below |
| `scm-wf-context` | The main page to the window | At each hello that wants no slices, or before any row is kept | The context (below) |

A hello's `slices` is the number of slices the window wants from the rows the main page keeps for its spectrogram, 0
when it wants none; `every` is the rows per slice and `seq` numbers the request. The window asks when it loads, when
its count of slices is set at or above the slices it holds, and when its rows per slice change, and asks again at each
hello until an answer with that `seq` comes. The fields of `scm-wf-rows`:

| Field | Meaning |
|---|---|
| `history`, `seq` | False for the rows of a frame as they come; true for an answer, with the request's `seq` |
| `bins`, `dx`, `rowInterval`, `channel` | The rows' bins, bin width (Hz), time between rows (s) and input channel (0-based), as in the frame (Section 8) |
| `rows`, `flags`, `data` | The rows in the message; a `Uint8Array` of their flags (bit 0: the data before the row do not follow on); a `Float32Array` of `rows` × `bins` levels in dBFS, the oldest row first; both copies, handed over (transferred) |
| The context | `rate` (the input's rate, Hz); `off` and `shift` (the offset from dBFS to the unit shown and the shift of the level scale's ends, as the spectrogram's, `sgScale`, Section 22.6); `unit`; `log`, `fLo` and `fHi` (the frequency axis, logarithmic or not, and its lowest and highest frequency, 0 for the defaults; Section 8); `fftWindow` (the spectrogram's window as its list names it); `held` (the main page's display held) |

An answer holds the slices themselves: every `every`-th row the main page keeps, back from the newest, at most `slices`
of them, the oldest first, each flagged when one of its `every` rows follows a break, the oldest row kept counting
none, as the spectrogram marks none on it. The window takes an answer only to its request in force and rebuilds its
stack from it; to a request made because more slices were wanted, only an answer with more slices than it holds. Rows
of other settings (bins, bin width, row interval or channel) start its stack again. The main page counts the window as
open as it counts the X–Y window (Section 33.2): a window of its origin that is not closed and whose last hello is
less than 3 s old (`wfCheck`, once a second), found again across a reload of the main page; the window closes itself
when the main page closes.

### 35.3 The rows asked for

While the window counts as open, the main page's `views` message (Section 8) asks for `spectrogram` with the
spectrogram unticked too, and a change of the window's state sends `views` again. The rows are the spectrogram's: its
channel, FFT length, window and overlap, as set on the main page.

### 35.4 The window's display

The settings, kept in the browser (`data-persist`, under `scm-ui:/static/waterfall.html:<id>`): Slices (`wf-slices`:
20, 40, 60, the default, 100 or 200); One slice every (`wf-every`: 1, the default, 2, 5, 10 or 20 rows); Angle
(`wf-angle`: 0, 20, 30, 45, the default, or 60°); Height (`wf-height`: 30, 40, 55, the default, or 70 %); Draw
(`wf-draw`: `filled`, the default, or `lines`); Colouring (`wf-colour`: `channel`, the default, or `map`, with
`wf-cmap`: viridis, magma, inferno, cividis, plasma or turbo); Floor (`wf-floor`: `none`, the default, or −160 to −60
dBFS in steps of 20 dB); Top (`wf-top`: 0, the default, −20, −40 or −60 dBFS) and Bottom (`wf-bottom`: −200 to −80
dBFS in steps of 20 dB, −140 by default). The level lists are labelled in the unit shown, each value plus `shift`, as
the spectrogram's (Section 22.6), and the heading's Top and Bottom (`wf-top-dn`, `-val`, `-up` and the same for
`wf-bottom`; Section 9.2) step through them. Clear (`wf-clear`) empties the stack, which starts again from the next
row.

The geometry is the plan's Eqs. (295) and (296) in device pixels of the plot area, $W$ by $H$: a slice takes
$h_s = \mathrm{round}(\eta H)$; the steps are $\Delta y = \max(1, \lfloor (H - h_s)/(N - 1) \rfloor)$ and
$\Delta x = \mathrm{round}(\Delta y \tan\varphi)$, at most what leaves the front slice half the width; the front
slice's baseline is the last row, and the newest slice's lies $(N - 1)\Delta y$ above it and $(N - 1)\Delta x$ to the
right. A slice's level in each pixel column is the largest bin in the column, or where the bins are wider than a pixel
the two around its centre interpolated (as the spectrogram's `sgColumns`), plus `off`; it is drawn from the bottom of
the scale (the baseline) to its top (the slice's height), and at the baseline below the floor. The drawing is design B
of the plan's Section 80.3: the picture is a transparent canvas of $W \times H$; a new slice copies it one step toward
the front, $(-\Delta x, \Delta y)$, into a second canvas, and is drawn at the back with `destination-over`, its stroke
first and its fill after it. Every slice is drawn again, back to front with `source-over`, after a change of the
settings, of the plot's size or of the context, after $N$ slices added by the shift, and once when no slice has come
for 1 s. A slice is filled with its colour at 15 % over the plot's background (by level, the colour map at 40 %), or,
drawn as lines, with the background; its line is its channel's colour (`--ch1` to `--ch4`), or a vertical gradient
through the colour map from its baseline to the top of its height; a slice with a break among its rows takes
`--marker`. Under the picture lie the floor's outline and a line from front to back at each frequency of the axis's
grid.

The labels: the frequencies under the front slice, with the axis's unit at its end; the level scale at the front
slice's left edge, with the unit above it; the times at the slices' right ends, 0 at the newest and negative toward the
front, in steps of 1, 2 or 5 times a power of ten (`niceStep`), each kept 16 px from the last. The plot is marked held
as the main page's display is, and "no new row for 3 s" after $\max(3, 3\,T_\mathrm{row})$ seconds without a row, for
rows $T_\mathrm{row}$ apart. The side panel has two value lines, the slices held of $N$ with the time between them,
the stack's span and the angle drawn where whole pixels make it differ by more than half a degree from the one chosen
(the whole line in its tooltip), and the rows' input, FFT length and window; and one message line, about the main page.

### 35.5 Checks

`frontend/checks/waterfall_page_check.js` (the window in Node: its requests, the slices it keeps, the geometry and
design B's drawing calls), `frontend/checks/page_logic_check.js` (the main page's part: the button, the views, the
rows posted and the answers), `frontend/checks/waterfall_render_check.py` (in a headless Edge: design B against a full
repaint in the browser's canvas, the cost of each, the button and the rows reaching the window) and the page lists of
`frontend/checks/header_check.js` and `replies_check.js`; plan, Section 80.7.

"""

README_PAIRS = [
    ("  ends it. It closes with the main page (`notes/framework/interfaces.md`, Section 33).\n",
     "  ends it. It closes with the main page (`notes/framework/interfaces.md`, Section 33).\n"
     "- **3D waterfall**: the spectrogram's 3D button opens a window of its own that draws the spectrogram's rows one\n"
     "  behind another in an oblique view, as the SR785's waterfall: the newest slice at the back, at the top right, and\n"
     "  each older one a step of whole pixels toward the front, at the bottom left. Its Slices panel sets the slices (20\n"
     "  to 200), one slice every 1 to 20 rows, the angle (0° to 60°) and the share of the height a slice takes; its Look\n"
     "  panel draws the slices filled or as lines with the hidden parts removed, in the channel's colour or by level\n"
     "  through a colour map, with a floor below which levels lie at the baseline, and the level scale's Top and Bottom,\n"
     "  which its heading steps too. While it is open the main page asks for the spectrogram's rows even with the\n"
     "  spectrogram unticked, and fills the stack from the rows it keeps. A new slice moves the picture one step and is\n"
     "  drawn behind what is there, so that it costs one copy and one line whatever the count. It closes with the main\n"
     "  page (`notes/framework/interfaces.md`, Section 35).\n"),
    ("JavaScript error, and the window closing itself when the main page closes. Screenshots go to `--out DIR`;\n"
     "`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` choose the builds.\n",
     "JavaScript error, and the window closing itself when the main page closes. Screenshots go to `--out DIR`;\n"
     "`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` choose the builds.\n"
     "\n"
     "```powershell\n"
     "node frontend\\checks\\waterfall_page_check.js\n"
     "```\n"
     "\n"
     "runs the 3D waterfall window's `waterfall.js`, with `display.js`, `plot.js`, `units.js` and `colormaps.js`, in Node\n"
     "against stand-ins for the browser's document, its canvases and the main page, posts it the main page's messages, and\n"
     "checks what it asks for, the slices it keeps (the answer to its request, one slice every so many rows, the breaks,\n"
     "rows of other settings), the geometry of plan Eqs. (295) and (296), and the drawing calls of design B: the picture\n"
     "copied one step toward the front, the new slice's stroke and then its fill drawn behind what is there with\n"
     "`destination-over`, and every slice drawn again after a change, after N slices and when the slices stop. No browser\n"
     "is used.\n"
     "\n"
     "```powershell\n"
     "& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\waterfall_render_check.py\n"
     "```\n"
     "\n"
     "serves the pages from `frontend/web`, without an engine or a gateway, and opens the 3D waterfall in a headless Edge:\n"
     "made-up rows posted as the main page posts them; in the browser's own canvas, a slice added by the shift must give\n"
     "the picture a full repaint gives, pixel for pixel as shown but for the edges' rounding; it prints the time a slice,\n"
     "a frame and a full repaint take. Then the main page's 3D button, clicked as a person would, opens the window, and\n"
     "rows handed to the main page's spectrogram code reach it. Screenshots go to `--out DIR`.\n"),
]


def edit(path, pairs, extra=None):
    raw = path.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit(f"{path.name}: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{path.name}: a passage found {n} times:\n{old[:100]}\nnothing written")
        text = text.replace(old, new)
    if extra:
        text = extra(text)
    return text, bool(crlf)


def long_lines(texts):
    return [l for t in texts for l in t.split("\n")
            if len(l) > 120 and not l.startswith("|") and not l.startswith("$$")]


def main():
    long = long_lines([SECTION, CONTRACT_SECTION] + [b for _, b in README_PAIRS] + [b for _, b in PLAN_PAIRS])
    if long:
        sys.exit(f"{len(long)} new lines over 120 characters, the first: {long[0][:80]}; nothing written")

    def append_section(text):
        if "\n### 80.7 " in text:
            sys.exit("plan: Section 80.7 is already there; nothing written")
        if "\n## 81. " in text or text.rfind("\n## ") != text.find("\n## 80. "):
            sys.exit("plan: Section 80 is not the last section; nothing written")
        for taken in ("\\tag{299}", "\n*Table 181.", "\n![Figure 209]"):
            if taken in text:
                sys.exit(f"plan: {taken.strip()} already taken; nothing written")
        return text.rstrip("\n") + "\n" + SECTION

    def insert_contract(text):
        if "\n## 35. " in text:
            sys.exit("interfaces: Section 35 is already there; nothing written")
        if text.count("\n## References\n") != 1:
            sys.exit("interfaces: the References heading not found once; nothing written")
        return text.replace("\n## References\n", "\n" + CONTRACT_SECTION + "## References\n")

    out = [(PLAN, *edit(PLAN, PLAN_PAIRS, append_section)), (CONTRACT, *edit(CONTRACT, CONTRACT_PAIRS, insert_contract)),
           (README, *edit(README, README_PAIRS))]
    for path, text, crlf in out:
        path.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
        print(f"{path.name}: written")


if __name__ == "__main__":
    main()
