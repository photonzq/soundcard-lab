### 142.3 A slice is dropped only once its whole render has left the plot box: the rule in force, and the cases

The user then answered that nothing was touched when the loss happened, that the pile went bit by bit, a couple of
slices at a time, and that it can be the pile draining; they proposed that a slice be drained only once its entire
render has moved out of the view frame. Each event of Section 142.2 drops the pile at once, or in the window's first
second, so these answers leave the drain itself. This subsection checks the proposed rule against the code, explains
why slices can still seem to vanish instead of sinking out, and sets out three cases (Figures 414 to 417).

**The window already drops a slice only once no pixel of it can show in the plot box.** The picture is the plot area
in device pixels, and the window copies it into the plot box, so the box's edges cut every slice (Figure 414). A slice
at the $j$-th place past the front has its baseline $j\,\Delta y$ below the picture's last row and its right end at
$M_w - j\,\Delta x$; its curve rises at most $h_s$ above the baseline, and its line, of width $w$ device pixels, adds
$w/2$ on each side of the curve. Through the lower edge it can show while $j\,\Delta y < h_s + 1 + w/2$, the 1 being
the last row's own height. Eq. (369) keeps the places up to $\lceil (h_s + w)/\Delta y \rceil$, which is at least the
last such place, since the two bounds differ by $(h_s + 1 + w/2) - (h_s + w) = 1 - w/2 \le 1/2$, less than one step
$\Delta y \ge 1$. Through the left edge it can show while the fill's right end or the line's last point, at
$M_w - j\,\Delta x - 1/2$, reaches into the picture, $j\,\Delta x < M_w + \max(0, (w - 1)/2)$; Eq. (369)'s
$\lceil M_w/\Delta x \rceil$ is at least the last such place while $(w - 1)/2 \le \Delta x$, which holds for every
line width up to 3 device pixels (the window takes $w$ as the pixel ratio rounded, `drawSlice` in `wf3d.js`). A slice
is therefore dropped one place after it has left, or later, never while any pixel of it can show.

With the window's default settings (Slices 60, Angle 45°, Height 55 %) on a canvas of 1200 by 600 px at a pixel ratio
of 1, and the window's margins (64 px left and 72 px right, `draw` in `waterfall.js`; 18 px above and 30 px below,
`Plot` in `plot.js`), the plot box is $W = 1064$ by $H = 552$ device pixels. Eqs. (295) and (296) give
$h_s = \mathrm{round}(0.55 \cdot 552) = 304$, $\Delta y = \lfloor (552 - 304)/59 \rfloor = 4$,
$\Delta x = \mathrm{round}(4 \tan 45°) = 4$ and $M_w = 1064 - 59 \cdot 4 = 828$, and Eq. (369) gives
$j_\mathrm{max} = \min(\lceil 305/4 \rceil, \lceil 828/4 \rceil) = \min(77, 207) = 77$, against 76 as the last place
that can show through the lower edge. The window keeps $60 + 77 = 137$ slices, and a slice sinks 77 steps past the
front, through all 304 px of its height, before it is dropped: the pile is deeper than the stack.

**A batch of rows moves the pile several steps at once.** The window draws once for each batch of rows that the main
page hands it (`takeRows`, then one draw at the next animation frame), and the gateway sends the page its spectrogram
rows once a pass, 30 passes a second (`--fps`, `main.cpp`), or less often where the page's redraw rate is capped
(`max_rate`, `gw_core.cpp`; the choices of 30, 20, 15 and 10 a second in `display.js`). With $r$ the spectrogram's
rows a second (at most 100, `kSgramMaxRowsPerS` in `processing.h`), $e$ the rows a slice (One slice every) and $f$ the
batches a second, each draw finds the pile moved by

$$s = \frac{r}{e\,f}\ \text{slices}, \qquad \delta = s\,\Delta y\ \text{device pixels}. \tag{522}$$

At $r = 100$, $e = 1$ and $f = 30$, $s = 100/(1 \cdot 30) = 3.3$ slices and $\delta = 3.3 \cdot 4 = 13.3$ px a draw.
With the redraw rate capped at 10 a second, $s = 100/(1 \cdot 10) = 10$ and $\delta = 40$ px; with one slice every 2
rows at 30 a second, $s = 1.7$ and $\delta = 6.7$ px; at 20 rows a second, $s = 0.67$ and $\delta = 2.7$ px. A slice
whose highest point stands less than $\delta$ above the box's lower edge at one draw lies wholly below it at the next.
Since a batch moves the whole pile, several slices leave together. The slices of the pile show only toward the left,
the deeper ones the further left, as a slice $j$ places past the front ends at $M_w - j\,\Delta x$, so they leave at
the bottom left: a couple of slices, draw by draw, as the user saw. A tall slice, with a line at 80 % of $h_s$, sinks
through $0.8 \cdot 304 = 243$ px in $243/13.3 = 18$ draws, which reads as sinking. A slice with nothing above a floor at
a fifth of $h_s$, 61 px, is gone within $61/13.3 = 4.6$ draws, and within 2 at 40 px a draw. A slice stays past the
front for at most $j_\mathrm{max}\,e/r = 77 \cdot 1/100 = 0.77$ s.

**The cases.**

- **Case A, as now (Figure 415).** Nothing is built. The rule the user proposed holds with the plot box as the view
  frame; what looks like a slice dropped is a slice that sank out between two draws. Fewer slices a draw make the
  sinking plainer with nothing built: one slice every 2 rows or more, or the redraw rate left automatic.
- **Case B, the picture under the left and lower margins (Figure 416).** The picture would cover the plot box and the
  margins left of it and below it, 64 and 30 px; the stack keeps its place, its front baseline on the box's lower
  edge; and the labels and the frame are drawn over the picture. Eq. (369) with the margins added gives
  $j_\mathrm{max} = \min(\lceil (304 + 1 + 30)/4 \rceil, \lceil (828 + 64)/4 \rceil) = \min(84, 223) = 84$, 7 places
  more: a slice goes on 30 px further, about two draws at 13.3 px a draw, before it is dropped, while the steps a draw
  stay those of Eq. (522). The slices then lie behind the level labels and the frequency labels, which the window
  writes into those margins; their fills, mixed over the plot's background (`Wf3d.styles`), show as a tint over the
  margins' own background; and the picture grows by 12 %, from 1064 by 552 to 1128 by 582 device pixels, and each new
  slice's copy with it. Margins painted over the picture would look as case A does.
- **Case C, a drop of slices that could still show reported (Figure 417).** Wherever the window drops slices other
  than by the drain (a trim to a lower `keepCount()`, a stack rebuilt from the main page's rows, or rows of other
  settings), it would compare the slices dropped with those the picture last drew, $i_0 + n + j_\mathrm{max}$ of the
  picture's own geometry. Where any of them could still show, it would write one line to the window's console and to
  its side panel's message line: the count, the cause (for a trim the plot's size before and after, for a rebuild the
  request it answered, for rows of other settings which of the bins, the bin width, the row interval and the channel
  changed) and the time. A drain past the box's edges says nothing, nor does Clear, the user's own action. This
  answers in use, with no reproduction run, whether anything drops a slice that can still show, and what; it goes
  with case A or with case B. It costs one comparison a slice, with a geometry already computed. The message line
  keeps its two reserved lines, and the note that the main page is closed, which the line also shows, would take
  precedence. The cause is known only once a loss happens again.

**Recommendation: case A with case C.** The rule the user asked for is the code's rule; what remains open is whether
some other path drops a slice that can still show, and case C would name it the next time it happens. Case B gives a
slice about two more draws on its way out and puts the pile behind the labels.

![Figure 414](figures/framework_waterfall_drain_edges.png)

*Figure 414. The 3D waterfall's stack and the pile past its front in the plot box, drawn as the window draws them with
a toy geometry of 12 slices so that each shows (synthetic slices: a floor, two low-frequency lines and a tone). The box
cuts each slice, and a slice is dropped once its whole render has passed the box's lower or left edge (case A, solid),
or the margins' outer edges with the picture under the margins (case B, dashed). The window draws the pile in the
stack's colour; here it takes a second colour.*

![Figure 415](figures/framework_waterfall_drain_now.png)

*Figure 415. Case A, as now: the window keeps the stack and the places past its front that can still show, the plot
box cuts the picture, and the plot shows it once a batch of rows, so a low slice can sink out between two draws.*

![Figure 416](figures/framework_waterfall_drain_margins.png)

*Figure 416. Case B: the picture also covers the margins left of the plot box and below it, a slice is kept until its
whole render has passed their outer edges, and the labels lie over the slices there.*

![Figure 417](figures/framework_waterfall_drain_check.png)

*Figure 417. Case C: where the window drops slices other than by the drain, it reports those that could still show,
with their count, the cause and the time, in its console and its side panel; a drain past the box's edges says
nothing.*
