## 153. Low-power drawing with sharp margins by tiling: the plot area a canvas of its own beside full-resolution margins costs what low-power drawing costs today

The user proposed keeping the static parts of a plot (the margins, the tick labels, the units and the axes) on
canvases of their own at the screen's full resolution and the plot area on a canvas at low-power drawing's resolution,
so that the text stays sharp while the waveform softens, and doubted that such a second canvas need cost much:
ideally the canvases do not overlap, and the compositor has nothing to blend. Section 151 asked the same question and
measured layers that overlap the plot (Section 151.2, Table 358): a layer of the plot's size over it cost much, strips
over the margins little. This section measures the user's design, with nothing overlapping, beside the plots as they
are and the layered designs, with the compositing on the processor and on this computer's graphics processor (Table
360, Figure 444), and lists the cases.

### 153.1 How it was measured

`scripts_archive/lowpower_text/layer_tiling_cost.py` draws a synthetic streaming plot of 1300 by 800 CSS pixels (its
margins 60, 14, 18 and 40 pixels, the plot area 1226 by 742) 30 times a second, with a trace of 1300 points that moves,
a grid of 10 by 8 lines, the frame, 18 tick labels and two units, in a headless Edge at a device pixel ratio of 2. It
takes the processor time of all of Edge's processes over 10 s, three rounds of each case, the medians, so that the
compositor's work counts with the page's. It differs from Section 151's benchmark in two ways that matter here: each
canvas that covers its area whole is opaque, as `plot.js` makes its canvases, and the plots as they are paint only the
band around the plot area at each frame, as a plot made with `keepAxes` does (interfaces.md, Section 9.9), where
Section 151's painted the whole canvas at every frame. The cases:

- **Today, full resolution** (`keep-full`): one canvas at 2 device pixels to a CSS pixel; the margins and the text
  painted once, the plot area with its grid, trace and frame at every frame.
- **Today, low-power** (`keep-low`): the same at 1 device pixel to a CSS pixel.
- **Tiled, plot area low** (`tile-low`), the user's design: the plot area a canvas of its own at 1, with its grid,
  trace and frame; the four margins canvases of their own at 2 around it, painted once with the text. No canvas
  overlaps another.
- **Tiled, all full** (`tile-full`): the same tiling with the plot area at 2 as well, so that what the tiling itself
  costs shows against `keep-full`.
- **Static under clear traces** (`under-low`): a canvas of the whole plot at 2 holding the backdrop, the grid, the frame
  and the text, painted once, under a clear canvas over the plot area at 1, cleared and given the trace at every frame;
  the plot area is blended.
- **Strips over the margins** (`strips-low`): `keep-low` with canvases at 2 holding the text over its left and lower
  margins, Section 151.3's design.

Each set ran twice, once with the compositing on the processor (`--disable-gpu`; Edge reported `gpu_compositing`
`disabled_software`) and once with the graphics processor allowed (Edge reported `gpu_compositing`, `2d_canvas` and
`rasterization` enabled on this computer's Intel Iris Xe Graphics). The whole run was made twice; the first used two
rounds of 8 s and did not yet read the feature status, the same flags giving the same paths.

*Table 360. The processor time of Edge's processes, in % of one core, for a synthetic streaming plot (1300 by 800 CSS
pixels, 30 frames a second) at a device pixel ratio of 2 in a headless Edge: the second run's medians of three rounds
of 10 s by process, and the first run's totals (medians of two rounds of 8 s). Every case kept 29.9 to 30.1 frames a
second. Script: `scripts_archive/lowpower_text/layer_tiling_cost.py`.*

| Case | Processor compositing: renderers | GPU process | All of Edge | GPU compositing: renderers | GPU process | All of Edge | First run, all: processor | First run, all: GPU |
|---|---|---|---|---|---|---|---|---|
| Today, full resolution | 71.9 | 15.1 | 88.6 | 3.0 | 69.9 | 75.3 | 89.5 | 88.7 |
| Today, low-power | 59.5 | 18.9 | 79.7 | 4.8 | 57.3 | 62.4 | 80.6 | 75.8 |
| Tiled, plot area low | 62.3 | 18.4 | 81.1 | 5.5 | 58.3 | 64.1 | 96.6 | 79.0 |
| Tiled, all full | 71.4 | 14.0 | 85.6 | 4.7 | 67.7 | 72.4 | 86.1 | 81.2 |
| Static under clear traces | 68.8 | 20.9 | 89.7 | 6.5 | 65.9 | 72.6 | 86.3 | 75.4 |
| Strips over the margins | 62.2 | 18.9 | 81.3 | 5.6 | 62.1 | 67.7 | 79.4 | 78.1 |

![Figure 444](figures/framework_layer_tiling_cost.png)

*Figure 444. The processor time of all of Edge's processes for each case of Table 360, the second run as bars, the
first run's totals as circles: the tiled plot with its plot area at low power costs what low-power drawing costs today,
within the spread between the runs. Drawing: `scripts_archive/lowpower_text/fig_layer_tiling_cost.py`.*

### 153.2 What the runs show

- **The tiling costs what low-power drawing costs today.** In the second run the tiled plot with its plot area at low
  power took 81.1 % of a core against 79.7 % with the compositing on the processor, and 64.1 % against 62.4 % on the
  graphics processor: 1.4 and 1.7 % more. In the first run its renderers and GPU process took 63.6 + 17.8 = 81.4 %
  against 59.9 + 20.1 = 80.0 %; its total of 96.6 % held 15.2 % of Edge's other processes, which no other case of that
  set had, and on the graphics processor it took 79.0 % against 75.8 %. The text and the margins are then drawn at the
  screen's full resolution for about nothing.
- **The tiling itself costs nothing measurable.** With the plot area at full resolution too, the tiled plot took 85.6 %
  against 88.6 % for one canvas on the processor and 72.4 % against 75.3 % on the graphics processor in the second
  run; in the first run its renderers and GPU process took 6.0 % more than one canvas's on the graphics processor. The
  differences fall either way within the spread between the runs, which reached 13 % of a core for the same case
  (today's low-power drawing on the graphics processor, 75.8 % and 62.4 %).
- **Blending the plot area costs some.** The static canvas under a clear canvas for the traces took 10.0 and 10.2 %
  more than low-power drawing in the second run (89.7 against 79.7, 72.6 against 62.4), 5.7 and $-0.4$ % in the
  first: less than Section 151's layer over the whole plot (86.9 to 140.3 %, Table 358), whose canvas below was painted
  whole at every frame, but more than the tiling, as the user expected.
- **Strips over the margins cost about what the tiling costs.** 1.6 and 5.3 % more than low-power drawing in the second
  run, $-1.2$ and 2.3 % in the first: the strips lie over margins that, with `keepAxes`, do not change from frame to
  frame, so that the compositor has little to blend there either.
- **Low-power drawing saves** 8.9 % of a core with the compositing on the processor and 12.9 % on the graphics
  processor in the second run, for a plot of this size.

### 153.3 The tiling against Section 151's strips

Both keep the text sharp under low-power drawing at a cost within a run's spread; they differ in what changes in the
code (`plot.js`, `lockin.js`'s `Plot` and the five page scripts that draw margin text themselves, Section 151.3, for
either):

- **The tiling (the user's design)** gives the plot area a canvas of its own and the margins canvases of their own. All
  of the margins is sharp: the text, the frame and the halves of the grid's edge lines that lie outside the plot area
  (Section 152). What a plot draws across the plot area's edge today goes to the canvas on its side: the frame, the
  grid's edge lines, a stale line wider than the plot area (`stale`), and what the page scripts draw in the margins.
  The pointer's coordinates, the zoom rectangle and the cursor's readout are placed against the plot area's canvas or
  a container holding the five canvases, and a change of the left margin (`labelMargin`) moves and resizes the plot
  area's canvas, which empties it.
- **The strips (Section 151.3, case S-a)** leave the plot's canvas whole at low-power resolution and lay canvases at
  full resolution over its margins, holding the text; the frame and the grid stay on the low-resolution canvas, and
  nothing drawn across the edge moves. It is the smaller change.

### 153.4 The cases for the user

- **T-a. The tiling.** The plot area at low power, the margins with their text, frame and edge lines at full
  resolution, at the cost of low-power drawing today; the larger change of the code (Section 153.3).
- **S-a. The strips (Section 151.4).** The text at full resolution, the frame and grid lines soft as the plot area's,
  at the same cost; the smaller change.
- **As it is.** Low-power drawing softens the text with the lines.

Section 151's session builds nothing on S-a without the user's word and agrees any such work with this one first, so
that either is built once.
