r"""framework_plan.md, Section 76.6: the two designs of a colour grading for the X-Y display, in the engine or in the
window (Eqs. 274 and 275, Table 158, Figures 181 and 182), appended after Section 76.5, the last of the file. The
choice is the user's. Argument: the repository root.

    python xy_grading_notes.py <repository root>"""
import sys
from pathlib import Path

TEXT = r"""
### 76.6 Colour grading: in the engine or in the window

The user asked for the X–Y display to be colour graded, as the scope's persistence is (`interfaces.md`, Section 24),
and whether that is easier with the engine's persistence code or in the page, as the Lock-in page keeps its X-Y trail.
Two designs follow (Table 158; Figures 181 and 182); the choice between them is the user's.

The Lock-in page's trail is not a grading. It keeps every frame of its history, drops those older than the persistence
set, and draws the rest again at every display frame in 12 bands of opacity by age (`lockin.js`, `trailAlpha` and
`drawPolar`). That suits its output rate, 10 frames a second in the user's run of Section 53. At 48 000 frames a second
per channel, a trail of 10 s would be 480 000 segments drawn again at every display frame. A grading of the X–Y
display must therefore add each run of frames into a buffer of hits once, as the engine's persistence does, wherever
it runs.

**In the engine.** The persistence's per-sample rule (`engine/src/persistence.cpp`, `add_interval`) already walks a
straight line in any direction from one pixel border to the next, and adds to each pixel the share of the interval's
time that the line spends in it. An X–Y picture would take each frame's column from channel X's value and its row from
channel Y's:

$$
x_i = (v_{X,i} - x_a)\,\frac{W}{x_b - x_a} , \qquad y_i = (y_b - v_{Y,i})\,\frac{H}{y_b - y_a} , \tag{274}
$$

where $v_{X,i}$ and $v_{Y,i}$ are frame $i$'s values of the two channels (FS), $[x_a, x_b]$ and $[y_a, y_b]$ the
picture's ranges, and $W$ by $H$ its size in pixels, row 0 at the top. This is the picture of `interfaces.md`, Section
24.2, with the column taken from a channel instead of from the time. The fading by records or seconds, the rescaling
of the weights, the square-root bytes and the deflated transfer stay as they are. The engine would count every frame of
the stream, with no trigger and no limit of span, since only the picture travels. It needs:

- a function that adds a run of frames to an X–Y picture;
- a second persistence state, fed with each poll's new frames, so that the scope's own persistence can run beside it;
- a command with the two channels, the two ranges, the picture's size and its length;
- a slot of its own in the results mapping, the eleventh, which means layout version 7 (versions 3 and 5 added slots
  the same way, after the others; `engine/src/results_layout.h`);
- the gateway's forwarding of the settings and of the picture, and the main page's posting of the picture to the
  window;
- the window's drawing through the main page's colour tables (`persistTable` in `frontend/web/app.js`).

**In the window.** The window would keep a buffer of weighted hits at its plot's pixels and add each trace that the
main page posts, with a copy of the same per-sample rule and fading in JavaScript and the same colour tables. Nothing
changes in the engine, the gateway or the messages. The window counts only the traces it receives, however: the gateway
sends a page at most one scope trace per pass of its loop, 30 passes a second by default (`--fps`; `interfaces.md`,
Section 8), so that of a span $T$ at most the share

$$
c = \min(1,\ n_\mathrm{pass}\,T) \tag{275}
$$

of the stream is counted, $n_\mathrm{pass}$ being the passes per second: $c = 30 \times 0.002 = 0.06$ for a span of
2 ms, $30 \times 0.01 = 0.3$ for 10 ms, and $c = 1$ from $T = 1/30$ s, 33 ms. A Lissajous figure that repeats fills in
either way; a rare event between the traces counted is missed. The traces must also come unreduced, at most 131 072
frames (Eq. 270).

In both designs a change of a range, by an auto range that moves, a zoom, or a new size of the window on equal scales,
starts the picture again, since its pixels would mean other values.

*Table 158. The two designs of a colour grading for the X–Y display.*

| | In the engine | In the window |
|---|---|---|
| Frames counted | Every frame of the stream | At most the share $c$ of Eq. (275): 6 % at 2 ms, 30 % at 10 ms, all from 33 ms |
| Longest span graded | Any | 131 072 frames (Eq. 270), 2.73 s at 48 kHz |
| Code reused | The per-sample line walk, fading, rescaling, bytes and deflating as they are; the colour tables | The same rules copied into JavaScript; the colour tables |
| What changes | Engine (a function, a second state, a command), the results layout (version 7), gateway, main page, window | `xy.js`, and the colour tables shared with the main page |
| What reaches the window | One picture of $W \times H$ bytes, deflated, 10 a second by default (`--persist-rate`) | The traces it receives already |
| A range changed | The window sends the new ranges; the engine starts the picture again | The window starts the picture again |

![Figure 181](figures/framework_xy_grade_engine.png)

*Figure 181. Colour grading in the engine: every frame of the stream added to an X–Y picture beside the scope's
persistence, the picture sent through the gateway and the main page to the window, and the window's ranges sent back
the same way. Drawing: `scripts_archive/frontend_edits/fig_xy_display.py`.*

![Figure 182](figures/framework_xy_grade_window.png)

*Figure 182. Colour grading in the window: each trace the main page posts added to a picture of the window's own;
the gateway's one trace per pass limits what is counted (Eq. 275). Drawing: as Figure 181.*
"""

plan = Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = plan.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = "  the range again sooner after the trace shrinks; a third moves the axes less often. The choice is the user's.\n"
if s.count(anchor) != 1 or not s.endswith(anchor):
    raise SystemExit("Section 76.5 is not the end of framework_plan.md as expected")
if "### 76.6" in s:
    raise SystemExit("Section 76.6 is there already")
s += TEXT
plan.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("appended Section 76.6 to framework_plan.md")
