r"""Notes of the X-Y window: framework_plan.md Section 76 (Eqs. 270 to 273, Tables 156 and 157, Figures 177 to 180)
appended at the end and reference [H12] after [H11]; interfaces.md Section 33 before its References, a row of Section
9.8's table of zoomed plots and a sentence on the scope's detail; frontend/README.md, a bullet on the main page's X-Y
button; hp_dsa_comparison.md, the orbit built (Table 3's row, Section 7's list, Section 8). Each anchor must occur
exactly once. Argument: the repository root.

    python xy_notes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
NOTES = ROOT / "notes" / "framework"


def patch(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"patched {path.name}")


SECTION_76 = r"""

## 76. The X–Y display: one input against another, in a window of its own

The SR785 has an orbit display, channel 2's time record plotted against channel 1's [H12, p. 2-57], which is an
oscilloscope's X–Y mode; the program had none (`hp_dsa_comparison.md`, Section 8). The user asked for it, with scales
that keep a circle round (1:1) or that each axis sets for itself, and suggested a pop-up window or a page of its own. Of
three designs the user chose a browser window of its own, opened from the main page's scope and fed by the main page.
This section records the three designs, how the window gets every sample, its scales and ranges, and the checks. The
window is not the Lock-in page's X-Y plot, which draws the lock-in's in-phase output against its quadrature output.

### 76.1 Three places for the display, and why a window of its own

The scope's settings, the number of points a trace is reduced to (`pixels`) included, are one set that the gateway keeps
for every page (`gateway/src/main_page.cpp`; `interfaces.md`, Section 8). Where the display draws therefore decides who
asks for its points, and whether the gateway must change. Table 156 compares the three designs, and Figures 177 to 179
show each.

*Table 156. The three designs considered for the X–Y display.*

| Design | Where it draws | Who supplies its traces | Room for a square plot | Gateway change | Verdict |
|---|---|---|---|---|---|
| A window of its own | A browser window opened from the scope's heading, which can be moved to another monitor and resized | The main page, which passes on each trace it receives and asks for every frame while the window is open | The window's own | None | Chosen (Figure 177) |
| A dialog over the main page | A non-modal dialog inside the main page, like the FFT dialog | The main page | What the main page's window leaves | None | Limited (Figure 178) |
| A page of its own | A page in the header's links, at a route of its own | The gateway, as for any page | The page's window | The gateway would serve the largest point count any page asks for | Limited (Figure 179) |

![Figure 177](figures/framework_xy_window.png)

*Figure 177. The design chosen: the main page passes on each scope trace to the X–Y window, which says hello once a
second; while the hellos come, the main page asks for every frame of the span, so that the engine sends the trace
unreduced. Drawing: `scripts_archive/frontend_edits/fig_xy_display.py`.*

![Figure 178](figures/framework_xy_dialog.png)

*Figure 178. A dialog over the main page, fed by the same traces: simple, but its plot has only the room the main
page's window leaves, which the main page's own plots share. Drawing: as Figure 177.*

![Figure 179](figures/framework_xy_page.png)

*Figure 179. A page of its own with its own scope traces: the gateway keeps one set of scope settings for every page, so
it would have to serve the largest point count any page asks for, and the page would still follow the span and the
trigger set on the main page. Drawing: as Figure 177.*

The window keeps the display out of the main page's room, which is what equal scales need: a circle stays round in any
plot, but it is only as large as the plot's shorter side. It needs no gateway change, because the main page, which
already receives the traces, passes them on with `window.postMessage`, and because the points the main page asks for
are the gateway's one setting. The window closes with the main page and stays open across a reload of it (Section
76.2).

### 76.2 The main page asks for every frame while the window says hello

The engine sends a trace's every frame when the trace has no more frames than the points asked for, and pairs of
minima and maxima otherwise (`engine/src/live.cpp`, `publish_scope_values`). The points asked for are twice the
`pixels` the page sends, which the gateway holds from 100 to 65 536 (`gateway/src/main_page.cpp`,
`kScopePoints / 2`). A trace of minima and maxima cannot be drawn one input against another, since the two values of
a pair come from different frames. The longest trace that can come unreduced has

$$
N_\mathrm{max} = 2 P_\mathrm{max} , \qquad T_\mathrm{max} = \frac{N_\mathrm{max}}{f_s} , \tag{270}
$$

where $P_\mathrm{max} = 65\,536$ is the gateway's largest `pixels` and $f_s$ the input's rate:
$N_\mathrm{max} = 2 \times 65\,536 = 131\,072$ frames, and $T_\mathrm{max} = 131\,072 / 48\,000 = 2.73$ s at 48 kHz,
$131\,072 / 96\,000 = 1.37$ s at 96 kHz and $131\,072 / 192\,000 = 0.683$ s at 192 kHz.

While the window is open, the main page asks for $P = \lceil \mathrm{round}(T f_s) / 2 \rceil + 1$ pixels for a span
$T$, or its plot's own width if that is more, so that a trace of $\mathrm{round}(T f_s)$ frames comes whole; the $+1$
covers a frame of rounding either way. A span of 10 ms at 48 kHz, 480 frames, asks for
$\lceil 480 / 2 \rceil + 1 = 241$; one of 2.7 s, 129 600 frames, asks for $64\,800 + 1 = 64\,801$. When $P$ would pass
65 536, the trace comes as minima and maxima whatever is asked for, so the main page then asks for no more than its
plot's own, and the window says that the span must be shortened. Because the scope's settings are shared, every page's
scope traces carry every frame while the window is open, at 4 bytes per frame and channel: at most
$131\,072 \times 4 = 524\,288$ bytes, 512 KiB, per channel and trace.

The main page posts each trace to the window at its own origin, with each channel's factor and unit as the main page
shows them (`linFactor`, `linUnit`), so that the window draws in FS, V or Pa as the scope does, and with the scope's
stopped and held states. The window says hello once a second and bye when it closes; it counts as open while it is not
closed and its last hello is less than 3 s old. The main page takes a hello from any window of its origin and posts
that window the newest trace at once, so that a window left open while the main page reloads is found again. The
window closes itself when the main page is closed (the opener's `closed`), not when the main page reloads; where the
browser keeps it open, it says that the main page is closed. The messages are in `interfaces.md`, Section 33.

### 76.3 Equal scales keep one unit per pixel on both axes, and the ranges are auto or by hand

On equal scales, the default, one unit takes as many pixels on both axes. Both ranges keep their centres $c_x$ and
$c_y$, and the axis that needs more units per pixel sets the scale, as on the FRA page's Nyquist plot:

$$
u = \max\!\left( \frac{x_b - x_a}{W}, \frac{y_b - y_a}{H} \right) , \qquad
x \in \left[ c_x - \tfrac{uW}{2}, c_x + \tfrac{uW}{2} \right] , \quad
y \in \left[ c_y - \tfrac{uH}{2}, c_y + \tfrac{uH}{2} \right] , \tag{271}
$$

where $[x_a, x_b]$ and $[y_a, y_b]$ are the ranges before (auto or by hand), $W$ by $H$ the plot area in pixels and $u$
the units per pixel of both axes. The render check's ellipse of 0.8 by 0.2 FS has the auto ranges $[-1, 1]$ and
$[-0.25, 0.25]$ in a plot area of 530 by 466 px: $u = \max(2/530, 0.5/466) = \max(0.003774, 0.001073) = 0.003774$ FS
per pixel, and $y$ becomes $\pm 0.003774 \times 466/2 = \pm 0.879$ FS. Both axes then take one grid step, so the
grid's cells are square, and a zoom keeps the scales equal (the shared `Zoom` with `equal`; `interfaces.md`, Section
9.8). Equal scales need one unit on both axes: with V along one and Pa along the other, the axes keep their own ranges
and the side panel says so. On independent scales each axis spans its own range.

The auto range of an axis rounds each end of the trace's extent $[v_\mathrm{lo}, v_\mathrm{hi}]$, of width
$\Delta = v_\mathrm{hi} - v_\mathrm{lo}$, out to a grid step after 5 % of room on each side:

$$
s = \mathrm{step}_{125}\!\left( \frac{1.1\,\Delta}{8} \right) , \qquad
a = s \left\lfloor \frac{v_\mathrm{lo} - 0.05\,\Delta}{s} \right\rfloor , \quad
b = s \left\lceil \frac{v_\mathrm{hi} + 0.05\,\Delta}{s} \right\rceil , \tag{272}
$$

where $\mathrm{step}_{125}$ rounds to 1, 2, 5 or 10 times a power of ten, at the thresholds 1.5, 3 and 7 (`niceStep`
in `plot.js`), and $[a, b]$ is the range. For the ellipse's $x$, $v = \pm 0.8$ FS: $\Delta = 1.6$ and
$1.1 \times 1.6 / 8 = 0.22$, so $s = 0.2$; $a = 0.2 \times \lfloor -0.88 / 0.2 \rfloor = 0.2 \times (-5) = -1.0$ and
$b = 1.0$, and the trace fills $1.6 / 2.0 = 80$ % of the axis. The scope's shared `niceRange` spans a fixed 8 steps,
as its grid of 8 divisions needs: there the step 0.22 is rounded up to 0.5, the range is $\pm 2$, and the trace fills
40 % of it. As in `niceRange`, a range is kept while the trace stays inside it and spans at least a third of it, so
that the axes do not move with every trace. By hand, the side panel's four values set the ranges before Eq. (271),
each lower value below its upper one; on equal scales the ranges typed lie inside the ones drawn, about their centres.

The window draws lines between successive frames, or points. The side panel gives the trace's frames and span, the rms
of each axis about its mean, and the correlation coefficient

$$
r = \frac{\sum_i (x_i - \bar x)(y_i - \bar y)}{\sqrt{\sum_i (x_i - \bar x)^2 \, \sum_i (y_i - \bar y)^2}} , \tag{273}
$$

where $x_i$ and $y_i$ are the two inputs' values at frame $i$ and $\bar x$, $\bar y$ their means. For
$x = A \sin\theta$ and $y = B \sin(\theta + \varphi)$ over whole periods the means are zero, the mean of
$\sin\theta \sin(\theta + \varphi)$ is $\cos\varphi / 2$ and that of $\sin^2\theta$ is $1/2$, so
$r = (AB \cos\varphi / 2) / \sqrt{(A^2/2)(B^2/2)} = \cos\varphi$, and the rms values are $A/\sqrt 2$ and $B/\sqrt 2$. The
ellipse's $\varphi = 45°$ gives $r = \cos 45° = 0.7071$ and the rms values $0.8/\sqrt 2 = 0.5657$ and
$0.2/\sqrt 2 = 0.1414$ FS, as Figure 180 shows. A trace held or stopped is marked as on the scope, and one without a
successor for 3 s is marked stale. The window's settings are kept in the browser, as every page's are
(`interfaces.md`, Section 8.3).

![Figure 180](figures/xy_window_scales.png)

*Figure 180. The X–Y window at the size it opens, with the pages served statically and a synthetic trace posted to it,
$x = 0.8 \sin\theta$ and $y = 0.2 \sin(\theta + 45°)$ FS. Left, equal scales: one unit per pixel on both axes, and the
ellipse 4 times as wide as it is tall. Right, independent scales: each axis spans its own auto range, and the ellipse
fills the plot. Screenshots: `scripts_archive/frontend_edits/xy_window_shots.py`; sheet: `xy_window_figure.py` in the
same folder.*

### 76.4 Checks

`frontend/checks/page_logic_check.js` checks the main page's side in 18 checks. The button opens `/static/xy.html` in
the window `scm-xy`. The points asked for are 241 for 10 ms at 48 kHz, 24 001 for 1 s, 64 801 for 2.7 s and the plot's
own for 10 s. Every value of a trace, its channels, its points, its factors and its units are posted to this origin
only, and a trace of minima and maxima is marked as such. The points fall back without a hello for 3 s, after a bye
and with the window closed; a hello posts the newest trace at once; messages from another origin change nothing. All
663 checks of the file pass.

`scripts_archive/frontend_edits/xy_window_shots.py` renders the window in a headless browser with the pages served
statically, so that nothing attaches to an engine. A stand-in opener counts the hellos and can be marked closed, and
synthetic traces are posted to the page at its own origin, as the main page posts them. The check measures the axes,
the units per pixel of each axis and the box of the pixels drawn in the Y input's colour. Table 157 gives the cases; no
case raised a page error.

*Table 157. The render check of the X–Y window (plot area 530 by 466 px unless stated; $u$ the units per pixel).*

| Case | Measured | Expected |
|---|---|---|
| A circle, $A = B = 0.5$ FS, $\varphi = 90°$, equal, auto | $u = 0.002575$ FS on both axes; drawn 389 by 389 px; $r = 0.0000$ | A circle $1.0/u = 388.3$ px across, plus the line's width |
| The ellipse of Figure 180, equal, auto | $u = 0.003774$ FS on both axes; drawn 425 by 107 px; $y$ to $\pm 0.879$ FS | $1.6/u = 424.0$ by $0.4/u = 106.0$ px; Eq. (271) |
| The same, independent, auto | $x$ over $[-1, 1]$, $y$ over $[-0.25, 0.25]$, 3.52 times more units per pixel along $x$; drawn 425 by 373 px | Each axis its auto range, Eq. (272) |
| By hand $x$ $[-1, 1]$ and $y$ $[-0.25, 0.25]$, independent | Those ranges exactly | The ranges typed |
| The same by hand, equal | $x$ over $[-1, 1]$, $y$ over $[-0.879, 0.879]$, one $u$ | The ranges typed inside the ones drawn, about their centres |
| By hand, "Y to" below "Y from" | Nothing drawn; the message on the plot; the frames and rms lines empty | Each lower value below its upper one |
| V along $x$, Pa along $y$ (input 2 a calibrated microphone), equal asked | Independent ranges; $y$ in µPa; the side panel's message | Equal scales only for one unit |
| Points, Gaussian noise with correlation $\rho = 0.6$, 20 000 frames | $r = 0.5945$; one $u$ | $0.6 \pm 0.0045$, the standard error $(1 - \rho^2)/\sqrt N$ |
| A zoom rectangle 45 % wide and 15 % tall, equal | One $u$; the circle drawn 346 by 346 px | Equal scales through a zoom |
| A trace of minima and maxima | Nothing drawn; "The trace has more than 131 072 frames: shorten the main page's time span" | Eq. (270) |
| Held; no trace for 4.5 s | "held" at the top right; "no new trace for 3 s" at the top | As the scope marks them |
| The main page closed | `window.close` called once; "The main page is closed: no new traces come." | The window closes with the main page |
| Windows of 1200 by 480 and 760 by 600 px | One $u$, the circle drawn 273 by 273 px in both; at 760 px the header's Display button, output indicator and Stop output lie over the links Filters and Calibration | Equal scales in any shape |
| Opened without the main page | The plot and the side panel say to open it from the main page's scope | No opener |

Neither check runs the window against a gateway and an engine: two real windows passing traces, the browser's popup,
its closing and a reload of the main page were not exercised. Each check stands in for the other page.

### 76.5 What is left open

- Spans longer than Eq. (270) allows come as minima and maxima. The engine could send every $k$-th frame instead, a
  small change in `publish_scope_values` (`hp_dsa_comparison.md`, Section 8); it is not built.
- The shared header needs a window 848 px wide inside: in a narrower one its right-hand group lies over the last page
  links, on every page (measured by the render check from 760 to 964 px in steps of 4 px). The X–Y window opens at
  980 by 680 px, 964 px wide inside, so its header is clear; a header that wraps its links in a narrow window is not
  built.
- The auto range's hysteresis keeps a range while the trace spans a third of it, as the scope's does. A half would fit
  the range again sooner after the trace shrinks; a third moves the axes less often. The choice is the user's.
"""

REF_H12 = """- [H12] Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, Revision
  1.6 (September 2023): the orbit display, channel 2's time record against channel 1's, p. 2-57.
  https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf
"""

SECTION_33 = r"""## 33. The X–Y window and the main page

The X–Y display runs in a browser window of its own, fed by the main page (plan, Section 76). It needs no route and no
message of the gateway: the gateway serves `/static/xy.html` as it serves every file of `frontend/web`, and the two
pages talk with `window.postMessage`.

### 33.1 Opening the window

The scope's heading on the main page has a button X–Y (`scope-xy`), which opens `/static/xy.html` in the window named
`scm-xy` with the features `popup,width=980,height=680`; a second press loads the page again in that window and brings
it forward. The window's header is every page's (Section 8.3), and its links open the other pages in their own
windows. The width leaves the header clear, which needs 848 px inside the window (plan, Section 76.5), and room for the
plot beside the side panel.

### 33.2 The messages

Both pages post at their own origin (`location.origin`) and ignore a message from another origin or one that is not an
object.

| Message | From, to | When | Fields |
|---|---|---|---|
| `scm-xy-hello` | The window to the main page (`window.opener`) | Once a second, from when the window has loaded | None |
| `scm-xy-bye` | The window to the main page | When the window closes or loads again (`pagehide`) | None |
| `scm-xy-trace` | The main page to the window | With every scope trace while the window counts as open, and at once at the first hello | Below |

The fields of `scm-xy-trace`:

| Field | Meaning |
|---|---|
| `channels`, `points` | The trace's channels, and its points per channel |
| `minmax` | The trace holds pairs of minima and maxima (the frame's flag `FLAG_MINMAX`); the window then draws nothing |
| `x0`, `dx` | The time of the first point from the trigger, and the time between points (s), as in the frame |
| `rate` | The input's rate (Hz) |
| `data` | A `Float32Array` of `channels` × `points` values, channel after channel, in full scale, copied from the frame |
| `factors`, `units` | Per channel, the factor from full scale to the unit the main page shows, and that unit (`FS`, `V` or `Pa`) |
| `stopped`, `held` | The scope is stopped; the display is held (Hold), as the main page marks its plots |

The main page counts the window as open while the window it knows is not closed and its last hello is less than 3 s
old, and checks that once a second (`xyCheck`). It takes a hello from any window of its origin as the window
(`ev.source`), so that a window left open while the main page reloads is found again, and a bye only from that window.
At each hello the window checks its opener: when `window.opener.closed`, it closes itself, and says that the main page
is closed if the browser keeps it open; without an opener it asks to be opened from the main page's scope.

### 33.3 The points asked for

While the window counts as open, the scope's `pixels` (Section 8) is the larger of the plot's own and
$\lceil \mathrm{round}(T f_s)/2 \rceil + 1$ for the span $T$ at the input's rate $f_s$ (`xyPixels`), so that the engine
sends every frame. The second applies only while it is at most 65 536, the gateway's largest, since a longer span comes
as minima and maxima whatever is asked for (plan, Eq. 270). While x is zoomed, the zoom's own rule applies as well
(Section 9.8). A change of the window's state sends the scope's settings again. The settings are every page's, so
every page's scope traces carry every frame while the window is open.

### 33.4 The window's display

The settings, kept in the browser (`data-persist`, under `scm-ui:/static/xy.html:<id>`): X input and Y input (`xy-x`,
`xy-y`; inputs 1 and 2 by default, a choice kept while that input exists); Scales (`xy-scale`: `equal`, the default,
or `independent`); Range (`xy-range`: `auto` or `hand`, with `xy-xlo`, `xy-xhi`, `xy-ylo` and `xy-yhi`); Draw
(`xy-draw`: `lines` or `points`). Equal scales apply only when both inputs have one unit (plan, Eq. 271), and the auto
range is the plan's Eq. (272). The zoom is the shared one, with equal scales (Section 9.8). The side panel has the
trace's frames and span; the rms of each axis and the correlation coefficient $r$ (plan, Eq. 273); and one message
line, the main page's state first, then the note on units. The plot is marked held or stopped as the scope is, and
"no new trace for 3 s" from the hello after 3 s without a trace.

"""

README_BULLET = """- **X–Y**: the scope's X–Y button opens a window of its own that draws one input against another, sample by sample,
  from the scope's traces: equal scales (1:1) or independent ones, auto or by-hand ranges, lines or points, with the rms
  of each axis and their correlation. While it is open the main page asks for every frame of the span, which comes
  whole up to 131 072 frames (2.7 s at 48 kHz). It closes with the main page (`notes/framework/interfaces.md`,
  Section 33).
"""

plan = NOTES / "framework_plan.md"
raw = plan.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "## 76." in s:
    raise SystemExit("framework_plan.md already has a Section 76")
s = s.rstrip("\n") + "\n" + SECTION_76
plan.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("appended Section 76 to framework_plan.md")
patch(plan, [
    ("  https://www.keysight.com/us/en/product/35670A/fft-dynamic-signal-analyzer-dc1024-khz.html\n- [S1] ",
     "  https://www.keysight.com/us/en/product/35670A/fft-dynamic-signal-analyzer-dc1024-khz.html\n" + REF_H12 + "- [S1] "),
])

patch(NOTES / "interfaces.md", [
    ("\n## References\n", "\n" + SECTION_33 + "## References\n"),
    ("| Lock-in | strip chart (streams); X-Y; phasor | time; equal scales; equal scales | no |\n",
     "| Lock-in | strip chart (streams); X-Y; phasor | time; equal scales; equal scales | no |\n"
     "| X–Y window | one input against another | equal scales, or each axis apart | no |\n"),
    ("  own samples and 32768, so that the part shown keeps a point or a pair per pixel; Home asks for the width again. The\n"
     "  frames sent grow with the zoom, which a slow link feels.\n",
     "  own samples and 32768, so that the part shown keeps a point or a pair per pixel; Home asks for the width again. The\n"
     "  frames sent grow with the zoom, which a slow link feels. While the X–Y window is open, the page asks for at least\n"
     "  every frame of the span when the gateway allows that many (Section 33.3).\n"),
])

patch(ROOT / "frontend" / "README.md", [
    ("  settings, listed on the Files page.\n- **Engine and events**",
     "  settings, listed on the Files page.\n" + README_BULLET + "- **Engine and events**"),
])

patch(NOTES / "hp_dsa_comparison.md", [
    ("cross-correlation against lag (Section 51.1); no autocorrelation and no orbit display (Section 8) |",
     "cross-correlation against lag (Section 51.1); no autocorrelation; the orbit is the X–Y window (Section 8) |"),
    ("orbit display of two scope traces against each other; statistics",
     "orbit display of two scope traces against each other, since built (Section 8); statistics"),
    ("instead, a small change in the same function. Each trace is then at most 512 KiB per channel (131 072 values of\n"
     "32 bits), sent with every new trace.\n",
     "instead, a small change in the same function. Each trace is then at most 512 KiB per channel (131 072 values of\n"
     "32 bits), sent with every new trace.\n\n"
     "**The orbit is built.** It is the program's X–Y window (`framework_plan.md`, Section 76): a browser window of its\n"
     "own, opened from the main page's scope, which draws one input against another on equal (1:1) or independent scales.\n"
     "While it is open the main page asks for every frame of the span, so that traces of up to 131 072 frames per channel\n"
     "come whole, as worked out above; longer ones still come as minima and maxima, and the window then asks for a shorter\n"
     "span. The engine's every-$k$-th-frame reduction is not built.\n"),
])
