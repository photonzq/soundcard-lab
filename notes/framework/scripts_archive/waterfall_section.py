"""framework_plan.md, Section 80: five ways to draw a waterfall of spectra and what each costs - what the SR785's manual,
REW's help and ARTA's manual draw (Table 178), the geometry (Eqs. 295 and 296, Figure 203), the five designs with one
flow diagram each (Figures 204 to 208; Eq. 297 for the floating horizon), their costs from the measured cost of a
stroked vertex (Eq. 298, Table 179), where the slices come from, and the decisions (Table 180); the references [A18],
[WB1] to [WB3], [H12] widened to the waterfall pages, and Table 29's row on the decay views. Section 80, Eqs. 295 to
298, Tables 178 to 180 and Figures 203 to 208 must still be free, and every passage must match once, or nothing is
written. Run from this folder."""
import re
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "framework_plan.md"

SECTION = r"""
## 80. Five ways to draw a waterfall of spectra, and what each costs

The waterfall is the established programs' view of spectra drawn one behind another in an oblique view, each a step in
front of the one taken before it. They use it for two things: the decay of a measured response, the decay views that
are the most offered feature still to build (6.5 of the 16 programs, Section 20), and the history of a live spectrum,
as the SR785 shows it [H12, p. 2-30]. The program has the main page's colour spectrogram, a picture of the same history
seen from above, and no waterfall. The user asked how a waterfall could be drawn efficiently. This section sets out how
three references draw one, gives its geometry, weighs five designs against their costs, each with its flow diagram,
and leaves the choices to the user. Nothing of it is built.

### 80.1 The references offset their slices in an oblique view, hide what lies behind and scroll live ones

Table 178 gathers what the SR785's manual, REW's help and ARTA's manual say about their waterfalls. Three things in
it decide how a waterfall is drawn. The slices are offset by a fixed step, so that a component at a constant frequency
forms a ridge across them. The SR785's View Count sets how many records are shown, its Trace Height the share of the
display's height that one record takes, and its Scroll Angle shifts each older record sideways, which, its manual says,
makes changes at a constant frequency easier to see but slows the display's updates [H12, p. 2-31]. What lies behind a
slice is hidden: ARTA draws lines with the hidden parts removed [M2, Figure 6.21, p. 115], REW fills its slices
[M6, graph_waterfall.html], and the SR785, with Hidden Lines set to Invisible, leaves out the parts of a new record
that lie behind the older ones [H12, p. 4-141]. A live waterfall scrolls: the SR785 adds each new record at the top, at
the back, moves the older ones down toward the front, and redraws every visible record when the measurement is paused,
since while it runs the scrolling can fall behind the records being stored [H12, pp. 2-30 and 4-138]. Without waterfall
storage it keeps no data of the older records at all, only their picture, which it scrolls as fast as it can
[H12, p. 2-30]: the picture is moved as a whole, the idea of design B below. The View Count and the Trace Height also
set which scroll angles are offered, the display takes the offered angle nearest to the one asked for, and Fast Angles
keeps only those that scroll faster, for a reason the manual gives only as the graphics architecture
[H12, pp. 4-138 to 4-139]; steps of whole pixels (Section 80.2) give such a discrete set of angles.

*Table 178. How three references draw their waterfalls; the pages are those of the SR785's manual [H12] and of ARTA's
manual [M2], and REW's entries are from its waterfall help page [M6, graph_waterfall.html].*

| What | SR785 | REW | ARTA |
|---|---|---|---|
| Slices | View Count 2 to 2048, above about 40 every $n$-th record drawn (p. 4-138); up to 2048 stored (p. 4-137) | Total Slices | the maximum number of FFT blocks, 60 in the dialog of Figure 6.20 (p. 114) |
| Their order | the newest at the top, at the back; the older ones scroll down to the front (pp. 2-30 and 4-141) | a slider chooses the slice at the front | time 0 at the back, later slices in front (Figures 6.19 and 6.21, pp. 113 and 115) |
| The view | Trace Height, 20 to 80 % of the plot's height (p. 4-140); a scroll angle among those the View Count and Trace Height allow, the older records shifted right as they scroll down for a positive angle and left for a negative one, and Fast Angles for those that scroll faster (pp. 4-138 to 4-141) | perspective along x, y and z, each of which can be turned off | oblique, the front at the bottom left and the back at the top right (Figures 6.19 and 6.21, pp. 113 and 115) |
| What lies behind | Hidden Lines Invisible removes the parts of a new record behind older ones (p. 4-141) | slices filled; an overlay drawn with transparency | lines with the hidden parts removed (Figure 6.21, p. 115) |
| Colour | not stated | the measurement's colour, or a scheme by level, banded or blended, with a colour bar | curves coloured by level; Jet, Grey, Copper or Cool, stepped or blended (p. 115) |
| The floor | Threshold, 0 to 99 % of the trace height (p. 4-141) | the colour scale's Top, Bottom and Range; levels below the Bottom take its colour | a range of 5 to 70 dB (p. 115) |
| Live data | scrolls while running; every visible record redrawn when paused (pp. 2-30 and 4-138) | none: a sweep or stepped-sine measurement, or an imported audio file | none: an impulse response, or a recorded signal by a short-time Fourier transform (p. 112) |

### 80.2 Each slice lies one fixed step from the next

The user asked for the stack to run from the bottom left to the top right: the front slice at the bottom left and the
back slice at the top right, as ARTA draws its decays [M2, Figures 6.19 and 6.21, pp. 113 and 115] and as the SR785
does with a negative Scroll Angle, which shifts the older records to the left as they scroll down [H12, p. 4-138].
Let the plot be $W$ by $H$ device pixels with $y$ downward, slice $k = 0$ the newest, at the back, and $k = N - 1$
the oldest, at the front, $v_{k,j}$ the level of slice $k$ at the frequency of pixel column $j$, in dB, and
$v_\mathrm{b}$ and $v_\mathrm{t}$ the levels at a slice's baseline and at its top. Slice $k$ is drawn at

$$x_{k,j} = x_j - k\,\Delta x, \quad y_{k,j} = y_0 + k\,\Delta y - \eta H\,s(v_{k,j}) \tag{295}$$

with $s(v) = \min(1, \max(0, (v - v_\mathrm{b})/(v_\mathrm{t} - v_\mathrm{b})))$, where $x_j$ is the column's place in
the newest slice, $y_0$ the newest slice's baseline, $\eta$ the share of the plot's height that one slice takes (the
SR785's Trace Height, 20 to 80 % [H12, p. 4-140]) and $(-\Delta x, \Delta y)$ the step from one slice to the next
older one, toward the front at the bottom left. The steps together take the rest of the height, so that

$$\Delta y = \mathrm{round}\!\left(\frac{(1 - \eta)\,H}{N - 1}\right), \quad \Delta x = m, \quad \varphi = \arctan\frac{\Delta x}{\Delta y} \tag{296}$$

with $m$ a whole number of pixels and $\varphi$ the stack's angle from the vertical, leaning to the right toward the
back. Both steps are whole device pixels, so that moving the picture by one step copies its pixels exactly. For a
plot of $H = 400$ pixels, $\eta = 0.55$ and $N = 60$ slices,
$\Delta y = \mathrm{round}(0.45 \times 400 / 59) = \mathrm{round}(3.05) = 3$ pixels, and the stack takes
$3 \times 59 = 177$ of the 180 pixels left. A step $\Delta x$ of 1, 2, 3 or 5 pixels gives $\varphi$ = 18.4°, 33.7°,
45.0° or 59.0°, the angles a scroll by whole pixels can reach. Figure 203 shows the geometry.

![Figure 203](figures/framework_waterfall_geometry.png)

*Figure 203. The geometry of Eqs. (295) and (296): 24 slices, the newest at the back (top right) and each older one
a step $(-\Delta x, \Delta y)$ further toward the front (bottom left); a slice takes the height $\eta H$. The slices
are synthetic, three decaying resonances over a falling floor, drawn back to front so that each covers what lies
behind it. Drawing: `scripts_archive/fig_waterfall.py`.*

### 80.3 Five designs, from repainting every slice to drawing on the GPU

**A. Every slice repainted, back to front** (Figure 204). Each slice is a polygon closed down to its baseline, filled
and then stroked, and the slices are drawn from the back to the front with the canvas's ordinary compositing, Source
Over [WB1, Section 9.1.4], so that each covers what lies behind it. Nothing is kept between frames but the rows, and
any change of the view shows at the next frame. A decay view, which changes only with its settings, is drawn this way
once per change; a live waterfall would draw every slice again for each new one.

**B. The picture shifted, and only the newest slice drawn behind what is there** (Figure 205). The waterfall is kept
as a picture of the plot's size with a transparent background. For each new slice the picture is copied one step
$(-\Delta x, \Delta y)$ toward the front, down and to the left, into a second canvas, and the new slice is drawn at
the back, at the top right, with the canvas's
compositing operation `destination-over` [WB2, Section 4.12.5.1.17]. Destination Over places what is there over what
is drawn, with $F_a = 1 - \alpha_b$ [WB1, Section 9.1.5], so that the new slice shows only where no nearer slice has
painted: the SR785's rule for a new record. With the newest slice at the front instead, the copy moves the picture one
step back and the slice is drawn with Source Over. Since the steps are whole pixels, by Eq. (296), the copy is exact. A
change of the view, its step, height, scale or colours, draws every slice again once, as design A does. A slice that
leaves the front still covers parts of those behind it until it has scrolled out of the plot; a repaint of every slice
once every $N$ new slices, and whenever the display stops, as the SR785 redraws when paused [H12, p. 4-138], shows
exactly the $N$ slices again. The view is oblique only: every slice moves by the same step, so no perspective shrinks
the older slices.

**C. A floating horizon, in pixels** (Figure 206). The method is T. J. Wright's for plotting a function of two
variables with its hidden lines removed [A18], whose paper was not read; here it is the following. For each pixel
column $j$ the picture keeps its horizon $h_j$, the smallest $y$ any slice has reached in that column. A new slice at
the back is visible where it rises above the horizon of everything nearer, which the step has moved $\Delta x$ to the
left and $\Delta y$ down:

$$h'_j = h_{j + \Delta x} + \Delta y, \quad \text{visible where } y_{0,j} < h'_j, \quad h''_j = \min(h'_j, y_{0,j}) \tag{297}$$

The $\Delta x$ columns at the right edge, which the shift has emptied, start with their horizon at the plot's bottom.
Only the visible pixels are written into the picture: the line and, if the slices are filled, the run from the line
down to the old horizon. It is exact for lines and needs no compositing, but it writes single pixels, so that its lines
are not smoothed, and more of the drawing is the program's own code than in design B.

**D. WebGL** (Figure 207). The slices are kept as rows of a floating-point texture. Each new slice uploads one row of
$M$ values, and at every frame the graphics processor draws the $N$ slices as strips with a depth test, which hides
what lies behind in any view: a true perspective, a rotation, the newest slice at either end. WebGL 2 has been
available across browsers since September 2021 [WB3], but no page of the program uses WebGL (a search of
`frontend/web` finds none). It would bring a second way of drawing into the pages, with a fallback for a browser
without it and for the checks, which run the pages' scripts in Node with stand-ins for the canvas, and the handling of
a lost context.

**E. The gateway draws the picture** (Figure 208). As the engine does for the X–Y picture (Section 76.7), the gateway
would draw the waterfall and send the picture's bytes, coded, to the page. The page draws almost nothing, but the
picture has the plot's size, so every change of the view, of the window's size, the angle, the scale or the front
slice, waits for the gateway's next picture, and a picture of $W H$ bytes goes out for each new slice.

![Figure 204](figures/framework_waterfall_repaint.png)

*Figure 204. Design A, every slice repainted: the slices are drawn from the back to the front at each new slice and at
each change of the view, each covering what lies behind it. Limited for a live waterfall, which costs $N M c_v$ a
slice, $c_v$ of Eq. (298); suited to the decay views, drawn once per change. Drawing:
`scripts_archive/fig_waterfall.py`.*

![Figure 205](figures/framework_waterfall_shift.png)

*Figure 205. Design B, the picture shifted: for each new slice the picture is copied one step toward the front, down
and to the left, in whole pixels, and only the newest slice is drawn, at the back, behind what is there (Destination
Over); a change of the view draws every slice once. Good: $M c_v$ and one copy a slice; the view is oblique only.
Drawing: as Figure 204.*

![Figure 206](figures/framework_waterfall_horizon.png)

*Figure 206. Design C, a floating horizon: the highest point of each pixel column is kept and shifted with the
picture, and a new slice writes only the pixels that rise above it, by Eq. (297). Limited: exact for lines, but its
pixels are not smoothed. Drawing: as Figure 204.*

![Figure 207](figures/framework_waterfall_webgl.png)

*Figure 207. Design D, WebGL: the slices kept in a texture, one row uploaded per new slice, and every slice drawn by
the graphics processor with a depth test at every frame. Open: any view, at the cost of bringing WebGL into the pages
with a fallback. Drawing: as Figure 204.*

![Figure 208](figures/framework_waterfall_gateway.png)

*Figure 208. Design E, the gateway draws: the picture drawn by the gateway and sent as bytes; every change of the view
waits for the next picture. Bad for a view the user turns and scales. Drawing: as Figure 204.*

### 80.4 A repaint of every slice costs N times one slice

The cost of drawing lines on a canvas was measured for the plots that stay put: in headless Edge without a graphics
processor, a plot of 1200 by 400 pixels with two traces of 2000 points took 2.30 ms a frame, and its axes alone 0.60
ms (performance_review.md, "Painting only the plot area"). A stroked vertex therefore costs

$$c_v = \frac{(2.30 - 0.60)\ \mathrm{ms}}{2 \times 2000} = 0.425\ \mu\mathrm{s} \tag{298}$$

on the processor. With $N$ slices of $M$ points a repaint of every slice costs at least $N M c_v$, and a new slice in
design B at least $M c_v$ and one copy of the plot's $W H$ pixels. For $N = 60$ slices of $M = 1200$ points, one per
pixel column of that plot, a repaint takes $60 \times 1200 \times 0.425\ \mu\mathrm{s} = 30.6$ ms and design B's slice
$1200 \times 0.425\ \mu\mathrm{s} = 0.51$ ms. At 10 new slices a second, design A spends 306 ms of every second, a third
of a processor, and design B 5.1 ms and ten copies; at 30 a second, 918 ms against 15.3 ms. A repaint once every
$N = 60$ slices adds $30.6 / 60 = 0.51$ ms a slice to design B, as much as its slice. REW's spectral decay graph uses
data on a logarithmic grid of 96 points per octave [M6, graph_csd.html], which over 20 Hz to 20 kHz is
$96 \log_2 1000 = 957$ points a slice, about one point per column of such a plot. These are lower bounds: the fills,
the copies and the work of a graphics processor were not measured. Table 179 compares the designs.

*Table 179. The designs' costs for $N$ slices of $M$ points in a plot of $W$ by $H$ device pixels, with the numbers for
$N = 60$, $M = W = 1200$, $H = 400$ and $c_v$ of Eq. (298); the last column names what a benchmark would settle.*

| Design | Each new slice | Each change of the view | Each frame shown | Not measured |
|---|---|---|---|---|
| A, every slice repainted | $N M$ vertices with their fills: 30.6 ms or more | the same | one copy of the picture | the fills |
| B, the picture shifted | $M$ vertices with their fills, 0.51 ms or more, and one copy of $W H$ = 480 000 pixels | as A | one copy | the copy, the fills |
| C, a floating horizon | one copy as in B, $W$ columns tested and the visible pixels written | $N W$ columns | one copy | all of it |
| D, WebGL | one texture row of $4 M$ = 4800 bytes | none: the graphics processor draws every frame | $2 N M$ = 144 000 vertices | all of it |
| E, the gateway draws | a picture of $W H$ bytes sent | a round trip to the gateway | one copy | the gateway's drawing |

### 80.5 The slices come from the spectrogram's rows or from an impulse response

The page keeps the spectrogram's rows already, a ring of levels in dBFS per bin (`sg.rows` in `frontend/web/app.js`),
and maps them onto the plot's pixel columns, the largest bin in each column (`sgColumns`). A live waterfall would take
a slice every $k$ rows from that ring, so that its $N$ slices span $N k$ rows of the spectrogram's history, and would
map them onto the columns the same way: the engine, the gateway and what they send would not change. The decay views
are slices of a measured impulse response instead, each the spectrum of a window moved along it: a sliding window, or
the cumulative spectral decay with the window's end held [M6, graph_waterfall.html], after Bunton and Small's
definition [M2, pp. 112–113], or REW's burst decay with Morlet wavelets [M6, graph_waterfall.html]. Computing them is
the work that the decay views' row of Table 29 counts; any of the designs above draws them.

### 80.6 What the user decides

Table 180 lists the choices; none of them is made.

*Table 180. Decisions for the waterfall.*

| Decision | Cases | Consequence |
|---|---|---|
| The design for a live waterfall | A; B; C; D | A: every slice for each new one, 30.6 ms or more at $N = 60$; B: one slice and one copy per new slice, an oblique view only; C: the same costs in pixels, lines not smoothed; D: any view, WebGL in the pages |
| The design for the decay views | A; the same as the live waterfall | A draws them once per change; one design for both is less code |
| Where the newest slice goes | At the back, as the SR785's while it runs; at the front, as its Oldest at Top when paused [H12, p. 4-141] | At the back it is drawn behind the older slices, which hide part of it; at the front it covers them |
| Slices filled or as lines | Filled, as REW's; lines with the hidden parts removed, as ARTA's | Both hide the same parts. In designs A and B a line hides what lies behind it only with a fill of the background's colour beneath it, so both cost the same there; in design C a line writes fewer pixels than a fill |
| Colour | One colour; by level, with the spectrogram's colour maps | A canvas path is filled and stroked with one style, so colour by level needs short segments or a vertical gradient per slice, from its baseline to its top |
| How many slices, and how often | $N$ and $k$ | The cost of a new slice grows with $N$ in design A, not in B; the history spans $N k$ rows |
| A floor | None; a level below which nothing is drawn, as the SR785's Threshold [H12, p. 4-141] | Removes the noise floor's clutter at the bottom of each slice |
| Measure first | A benchmark of the copy and the fills in headless Edge, and of WebGL in a browser with a graphics processor; or a choice on Table 179 as it stands | The copy and the fills decide how large design B's advantage over design A is |
"""

REFS = """- [A18] T. J. Wright, "A Two-Space Solution to the Hidden Line Problem for Plotting Functions of Two Variables", IEEE
  Transactions on Computers C-22(1), 28–33 (January 1973). doi:10.1109/T-C.1973.223597 (not read).
- [WB1] W3C, Compositing and Blending Level 1, Candidate Recommendation Draft, 21 March 2024: Section 9.1.4, Source
  Over (source placed over the destination, $F_a = 1$, $F_b = 1 - \\alpha_s$), and Section 9.1.5, Destination Over
  ("Destination is placed over the source", $F_a = 1 - \\alpha_b$, $F_b = 1$). https://www.w3.org/TR/compositing-1/
- [WB2] WHATWG, HTML Living Standard, Section 4.12.5.1.17, Compositing: `globalCompositeOperation` takes the values
  of the `<composite-mode>` and `<blend-mode>` properties of [WB1] (read 15 December 2026).
  https://html.spec.whatwg.org/multipage/canvas.html
- [WB3] MDN, WebGL2RenderingContext ("Baseline, widely available": available across browsers since September 2021),
  read 15 December 2026. https://developer.mozilla.org/en-US/docs/Web/API/WebGL2RenderingContext
"""
REFS_AFTER = "  https://www.rfc-editor.org/rfc/rfc6455\n"
H12_OLD = ("- [H12] Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, "
           "Revision\n  1.6 (September 2023): order analysis, pp. 2-55 to 2-57, with the orbit display, channel 2's time "
           "record against\n  channel 1's, p. 2-57. https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf\n")
H12_NEW = ("- [H12] Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, "
           "Revision\n  1.6 (September 2023): the waterfall display, pp. 2-30 to 2-31, and the Waterfall menu, pp. 4-137 "
           "to 4-141; order\n  analysis, pp. 2-55 to 2-57, with the orbit display, channel 2's time record against "
           "channel 1's, p. 2-57.\n  https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf\n")
DECAY_START = "| Decay views (waterfall, spectral and burst decay) |"
DECAY_OLD_END = "| To build | Windowed responses |"
DECAY_NEW_END = "| To build | Windowed responses; Section 80 weighs how to draw them |"


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        sys.exit("plan: mixed line endings; nothing written")
    text = raw.replace("\r\n", "\n")
    taken = [m for m in (r"\\tag\{29[5-8]\}", r"\n\*Table 1(78|79|80)\.", r"\n\*Figure 20[3-8]\.", r"\n## 80\. ",
                         r"\n- \[(A18|WB1|WB2|WB3)\]") if re.search(m, text)]
    if taken:
        sys.exit(f"plan: numbers already taken ({taken}); nothing written")
    last = [int(x) for x in re.findall(r"\n## (\d+)\. ", text)]
    if max(last) != 79:
        sys.exit(f"plan: the last section is {max(last)}, not 79; nothing written")
    long = [l for l in (SECTION + REFS).split("\n") if len(l) > 120 and not l.startswith("|") and not l.startswith("$$")]
    if long:
        sys.exit(f"plan: {len(long)} new lines over 120 characters, the first: {long[0][:80]}; nothing written")
    for old in (REFS_AFTER, H12_OLD):
        if text.count(old) != 1:
            sys.exit(f"plan: a passage found {text.count(old)} times:\n{old[:90]}\nnothing written")
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(DECAY_START)]
    if len(at) != 1 or not lines[at[0]].endswith(DECAY_OLD_END):
        sys.exit("plan: Table 29's row on the decay views not found once with its old end; nothing written")
    lines[at[0]] = lines[at[0]][: -len(DECAY_OLD_END)] + DECAY_NEW_END
    text = "\n".join(lines)
    text = text.replace(REFS_AFTER, REFS_AFTER + REFS).replace(H12_OLD, H12_NEW)
    text = text.rstrip("\n") + "\n" + SECTION
    PLAN.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print("plan: Section 80 appended; [A18], [WB1] to [WB3] added; [H12] widened; Table 29's decay row")


if __name__ == "__main__":
    main()
