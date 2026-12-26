"""The persistence picture's axes written down for pages and programs of one's own (the user's request after the
persistence example): interfaces.md, Section 24.7 (each pixel's time and level as the engine computes them, what a
program keeps itself, a worked example, the X-Y picture, the live check) and a pointer in 39.5; plan Section 50.13
(the record, and the defect found on the way: Single armed after a change made while stopped can lose its trace from
the picture); the archive index row. Commits HEAD's blobs of the shared files plus these edits, and this work's own
files from their working files, through the procedure of ../remote_fra_example/commit_example.py. Run from the
repository's root:

    python commit_axes.py <commit message file> <own path> ...
"""
import importlib.util
import os

SECTION_24_7 = r"""### 24.7 The picture's axes, for a page or a program that draws it

A page of one's own, or a program, that draws the persistence picture needs the time and the level of each pixel. The
picture's message carries the time axis but not the level range, which stays with whoever set it. This subsection
gathers what Sections 24.2 to 24.5 and the scope's settings give, as the engine computes it: `CMD_SCOPE_SET` and
`CMD_PERSIST_SET` in `engine/apps/engine_main.cpp`, `scope_feed` in `engine/src/trigger.cpp`, `persist_add` and
`add_per_record` in `engine/src/persistence.cpp`, and `publish_persist` in `engine/src/live.cpp`. The symbols: $f_s$
the input's rate (the state's `input.rate`), $W$ and $H$ the picture's width and height (its fields at bytes 32 and
36), and $v_\mathrm{min}$ and $v_\mathrm{max}$ a channel's level range in full scale.

**The span and the pre-trigger frames.** The engine turns the scope's span $T$ (the state's `scope.span`, in seconds)
and its position $a$ (`scope.position`, 0 to 1) into whole frames, each rounded half away from zero (`llround`):

$$
S = \mathrm{round}(T f_s), \qquad p = \mathrm{round}(a S).
$$

The trigger therefore lies $p$ frames into the span, which is the fraction $a$ of it only to within half a frame.

**The time axis.** The picture's header gives

$$
x_0 = -\frac{p}{f_s}, \qquad dx = \frac{S}{W f_s},
$$

in seconds from the trigger: $x_0$ is the left edge of column 0 and $dx$ the width of a column. Column $c$ covers the
times $x_0 + c\,dx \le t < x_0 + (c + 1)\,dx$. The trigger, $t = 0$, lies at column coordinate $pW/S$, and the
picture's right edge at $x_0 + W\,dx = (S - p)/f_s$. A program takes $x_0$ and $dx$ from the header rather than
computing them from the settings.

Time 0 is the trigger's interpolated crossing, not a whole frame. A trace triggered at the fractional input index
$\lfloor t_\mathrm{trig} \rfloor + \varphi$, with $0 \le \varphi < 1$, starts at frame
$\lfloor t_\mathrm{trig} \rfloor + 1 - p$ (`scope_feed`), so by Section 24.2's rule its span frame $k$, with
$0 \le k < S$, lies at

$$
t_k = \frac{k + 1 - \varphi - p}{f_s}, \qquad x_k = \frac{t_k - x_0}{dx} = (k + 1 - \varphi)\,\frac{W}{S},
$$

in column $\lfloor x_k \rfloor$. The first frame lies $(1 - \varphi)\,W/S$ columns right of the picture's left edge
and the last $\varphi\,W/S$ columns left of its right edge: one frame's width, $W/S$ columns, is shared between the
two edges by the trigger's fraction, and no line is drawn beyond the first and the last frame. While $S \ge W$ that
is less than a column. At short spans it is not: at 1 ms and 48 kHz, $S = 48$ frames over $W = 800$ columns are 16.7
columns a frame. The columns before a trace's first frame and after its last then stay dark in that trace, and over
many traces, whose fractions differ, the first and the last 17 or so columns are lit by only some of them and show
dimmer. An untriggered trace (Auto without a trigger, or Free) starts exactly $p$ frames before its nominal trigger,
so its frame $k$ lies at $x_k = kW/S$, as with $\varphi = 1$.

The scope's own trace (kind 1) has the same origin: its `x0` is the time of its span's first frame,
$(1 - \varphi - p)/f_s$ (Section 39.5). A program that lays the newest trace over the picture therefore plots its
value $m + k$ at $x_0^\mathrm{trace} + k/f_s$ on the same axis, and finds the trace's fraction as
$\varphi = 1 - (x_0^\mathrm{trace} f_s + p)$.

**The level axis.** The rows span the channel's level range as the sender set it (`ranges` of the `persist` message,
Section 24.5), row 0 at the top. With the level of one row

$$
\Delta = \frac{v_\mathrm{max} - v_\mathrm{min}}{H},
$$

a level $v$ lies at row coordinate $y = (v_\mathrm{max} - v)/\Delta$ (Section 24.2) and in row $\lfloor y \rfloor$, and
row $r$ covers

$$
v_\mathrm{max} - (r + 1)\,\Delta < v \le v_\mathrm{max} - r\,\Delta,
$$

its middle at $v_\mathrm{max} - (r + \tfrac{1}{2})\,\Delta$: $v_\mathrm{max}$ itself lies in row 0, and
$v_\mathrm{min}$ just below row $H - 1$. The engine keeps $v_\mathrm{min}$ and $v_\mathrm{max}$ as 32-bit floats
(`PersistConfig`), which moves a row's edges by at most a few parts in $10^8$ of the range; a program that redraws a
picture exactly uses the rounded values.

**What a program keeps itself.** The picture's message carries the width, the height, the settings' flags and the
sender's `seq`, but no level range, and the state's `persist` record does not hold the ranges either: the gateway
keeps them for the engine alone. A page or a program therefore keeps the ranges it sent together with the `seq` it
sent them with, and reads a picture against them only while the picture carries that `seq`; a picture with another
`seq` is of another sender's settings. It sends a range for every channel of the input, up to 8: a channel left out
keeps the range of the engine's previous setting, which may be another sender's, or $-1$ to $1$ FS on an engine that
has had none (`persist_keep`). The gateway sends one command per distinct range, each setting only its own channels
(Section 24.5), so each channel may have a range of its own. The width and the height, too, are taken from the
picture: the gateway holds the width within 16 to 1600, rounded down to a multiple of 4, and the height within 16 to
800 (Section 24.5).

**Units.** The levels are those of the input's samples after the input filter, in full scale. A page that shows a
channel in volts or pascals sends its axis's range divided by the channel's factor $k$ (Section 22.6) and labels the
rows in its own units, $k\,v$, as the main page does (`sendPersist` in `frontend/web/app.js`). The time axis has no
factor.

**The pixels a trace lights.** Once per trace, each column is lit from the lowest to the highest row that the straight
lines between the trace's frames cross within the column, both found as $\lfloor y \rfloor$ of the levels where the
lines enter and leave it, and clipped to rows 0 to $H - 1$. A column whose lines lie wholly above or wholly below the
range stays dark, so a trace that leaves the range is cut off at the top and the bottom row, not piled up there. Per
sample, the same lines are walked through the pixels, clipped to the picture, each pixel taking the share of the
line's time that it holds (Section 24.2). Both rules use the coordinates above.

**Brightness.** A byte is $b = \mathrm{round}(255\sqrt{h/h_\mathrm{max}})$ at fade 1 (Section 24.2), so a pixel holds
the share

$$
\frac{h}{h_\mathrm{max}} \approx \left(\frac{b}{255}\right)^2
$$

of the channel's brightest pixel, to within the byte's step: between $((b - \tfrac{1}{2})/255)^2$ and
$((b + \tfrac{1}{2})/255)^2$. Each channel is scaled to its own brightest pixel, so the bytes of two channels, or of two
pictures, are not on one scale, and the number of traces through a pixel is not in the picture.

**How the main page draws it.** The main page draws the picture over its plot area, horizontally from its axis's
position of $x_0$ to that of $x_0 + W\,dx$ and vertically over the whole plot area, whose level range is the one it
sent (`drawPersist` in `frontend/web/app.js`), in the colours of Section 24.5.
`frontend/examples/rest_persist_example.py` draws it with matplotlib's `imshow` over the extent $x_0$ to
$x_0 + W\,dx$ and $v_\mathrm{min}$ to $v_\mathrm{max}$, row 0 at the top.

**A worked example.** At $f_s = 48$ kHz with the scope's defaults, a span $T = 10$ ms and a position $a = 0.1$, and a
picture of $W = 800$ by $H = 400$ pixels over $\pm 0.05$ FS:

- $S = \mathrm{round}(0.010 \times 48\,000) = 480$ frames and $p = \mathrm{round}(0.1 \times 480) = 48$ frames;
- $x_0 = -48/48\,000\ \mathrm{s} = -1.000$ ms and $dx = 480/(800 \times 48\,000)\ \mathrm{s} = 12.5$ µs;
- the trigger lies at column coordinate $pW/S = 48 \times 800/480 = 80$, the left edge of column 80, and the right
  edge at $x_0 + W\,dx = -1\ \mathrm{ms} + 800 \times 12.5\ \mathrm{µs} = 9.000$ ms;
- $\Delta = (0.05 - (-0.05))/400 = 2.5 \times 10^{-4}$ FS a row; the level 0 lies at
  $y = (0.05 - 0)/(2.5 \times 10^{-4}) = 200$, in row 200, and a peak of 0.0316 FS at
  $y = (0.05 - 0.0316)/(2.5 \times 10^{-4}) = 73.6$, in row 73.

With a span of 1 ms instead, $S = \mathrm{round}(0.001 \times 48\,000) = 48$ and
$p = \mathrm{round}(0.1 \times 48) = \mathrm{round}(4.8) = 5$, so $x_0 = -5/48\,000\ \mathrm{s} = -104.2$ µs rather
than $-100$ µs, and $W/S = 800/48 = 16.67$ columns a frame. A trace with $\varphi = 0.0087$ has its first frame at
$x = (1 - 0.0087) \times 16.67 = 16.52$ and its last at $x = (48 - 0.0087) \times 16.67 = 799.86$: its picture is lit
from column 16 to column 799.

**The X-Y picture.** The X-Y picture (kind 9, Section 33.5) holds one plot, channel $X$ along the columns and channel
$Y$ along the rows, each frame joined by a line to the one before it unless a break lies between them, counted per
sample (Section 24.2), at
$x = (v_X - x_\mathrm{min})\,W/(x_\mathrm{max} - x_\mathrm{min})$ and
$y = (y_\mathrm{max} - v_Y)\,H/(y_\mathrm{max} - y_\mathrm{min})$ (`persist_add_xy`). Its header's $x_0$ is
$x_\mathrm{min}$ and its $dx$ is $(x_\mathrm{max} - x_\mathrm{min})/W$, in full scale; unlike the scope's ranges, all
four limits are in the state's `xy_persist` record (`x_lo`, `x_hi`, `y_lo`, `y_hi`). This follows from the code and
was not checked live with the rest.

**Checked.** `scripts_archive/remote_persist_example/axes_live_check.py` starts an engine and a gateway, takes Single
traces of what the computer's microphones hear, counted once per trace into a picture of 800 by 400 pixels, and draws
each picture again from its trace's samples by these rules. Both channels' pictures matched pixel for pixel in three
cases: a 10 ms span with the trace inside the range ($\varphi = 0.398$); the same span with the range at 0.3 times the
first trace's largest sample, 852 samples outside it and channel 1 lit only in columns 1 to 144, where its trace left
the range for the rest of the span ($\varphi = 0.453$); and a 1 ms span ($\varphi = 0.0087$, the example above). The
same check finds a setting with a different range on each channel taken as the engine's first. The engine's
`dsp_checks` (`check_persistence`) checks the row rule on its own.

"""

PLAN_AXES = r"""since one trace can miss the swing of a signal that wanders; with the range from half a second of traces, every trace
lay inside it.

**The picture's axes, written down for pages and programs of one's own.** At the user's request, interfaces.md,
Section 24.7 now gives each pixel's time and level as the engine computes them. The span and the pre-trigger frames
are rounded to whole frames, and the time axis follows from the header's $x_0 = -p/f_s$ and $dx = S/(W f_s)$. Time 0
is the trigger's interpolated crossing, and the trigger's fraction shares one frame's width between the picture's two
edges, up to 17 columns each at a 1 ms span. The rows span the level range with row 0 at the top. The section also
says what a program keeps itself, since neither the picture nor the state carries the level range. The live check
`scripts_archive/remote_persist_example/axes_live_check.py` drew pictures of single traces again from their samples
by these rules and matched them pixel for pixel in three cases; all its checks passed.

**A defect found on the way, not fixed.** Arming Single after a change of the span, the trigger, the position or the
trigger mode made while the scope was stopped can lose the single trace from the picture. While the scope is stopped
the gateway only keeps such a setting; Single then sends the scope's settings (`scope_set` in
`gateway/src/main_page.cpp`), and only after that command does the gateway find that they differ from those the
picture was started under and start the picture again (`persist_set`), which clears whatever the engine has counted
meanwhile. When the single trace ends before that second command, the trace is lost: the check's first form changed the
span to 1 ms while stopped, the engine's log shows `SCOPE_SET` and then `PERSIST_SET` within the same second, and no
picture of the single trace came. On the main page this happens when the user changes the span while stopped and
presses Single trace: the scope shows the trace and the persistence stays empty; a short span makes it likely, since
its trace ends soonest after the trigger. A fix would start the picture again before the scope's command rather than
after it (the engine already clears the picture by itself at the scope's command for a new span or position,
`live_set_scope` in `engine/src/live.cpp`). The check now applies its span with Run before it stops the scope.
"""

EDITS = {
    "notes/framework/interfaces.md": [
        ("""
## 25. A filter on each generator source
""",
         "\n" + SECTION_24_7 + """## 25. A filter on each generator source
"""),
        ("""shows $\\mathrm{round}(b\\sqrt{F})$, the fade $F$ being the 64-bit float at byte 64 when bit 17 is set. Channel $c$'s
picture spans the time from $x_0$ to $x_0 + W\\,dx$ from the trigger, in seconds, and the level range the program set,
row 0 at its top.""",
         """shows $\\mathrm{round}(b\\sqrt{F})$, the fade $F$ being the 64-bit float at byte 64 when bit 17 is set. Channel $c$'s
picture spans the time from $x_0$ to $x_0 + W\\,dx$ from the trigger, in seconds, and the level range the program set,
row 0 at its top; Section 24.7 gives each pixel's time and level, and what a program keeps itself."""),
    ],
    "notes/framework/framework_plan.md": [
        ("""since one trace can miss the swing of a signal that wanders; with the range from half a second of traces, every trace
lay inside it.
""", PLAN_AXES),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("""`doc_snippet_check.py` runs the decoding snippet of interfaces.md Section 39.5 on such pictures; `commit_example.py` commits""",
         """`doc_snippet_check.py` runs the decoding snippet of interfaces.md Section 39.5 on such pictures; `axes_live_check.py` checks the picture's axes of interfaces.md Section 24.7 on an engine and a gateway (pictures of single traces drawn again from their samples, pixel for pixel, three cases), and `commit_axes.py` commits that section with plan Section 50.13's record of it; `commit_example.py` commits"""),
    ],
}

spec = importlib.util.spec_from_file_location(
    "commit_example",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "remote_fra_example", "commit_example.py"))
commit_example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_example)
commit_example.EDITS = EDITS

if __name__ == "__main__":
    commit_example.main()
