## 152. The axes of the plots that keep them darkened frame by frame: grid lines at the edges outside the band repainted (fixed)

The user saw the axes of the main page's scope grow "thicker" with time after each change of an axis's scale, and
asked for the bug to be written down, fixed and looked for in the other figures. The plots that keep their axes
(interfaces.md, Section 9.9) paint at every frame only a band around the plot area and paint their margins again only
when what the margins hold changes. The grid lines at the plot area's top and left edges reached past that band, into
the margins, where each frame's translucent stroke fell on the last one's until the margins were painted again: a
line just outside the top and left edges went from the backdrop to black within a few seconds (Table 359, Figure
443). The fix makes the band one CSS pixel wider at the near edges and puts a grid value that a rounding error carries
past an edge on the edge.

### 152.1 What the frames left in the margins

A `Plot` made with `keepAxes` (`frontend/web/plot.js`, and `lockin.js` its own) lays the backdrop at each frame over
a band around the plot area in `begin()`, draws the grid and the traces, and in `frame()` paints the margins only when
their texts, size or colours changed (`paintMargins`). The grid, the frame and the zero lines are translucent black
(`--grid` `#0000000F`, `--frame` `#00000029`, `--zero` `#00000024` in `style.css`), so a pixel stroked again without
being painted over in between darkens at every stroke. With $a$ the part of the pixel the line covers, $\alpha$ the
stroke's opacity and $n$ the strokes, the pixel's distance from the backdrop's colour is

$$
D_n = D_\infty\left[1-(1-a\alpha)^n\right],
\tag{538}
$$

$D_\infty$ being the distance of the stroke's own colour, black, from the backdrop's: 434.7 of the 441.7 an RGB
distance spans, for the light backdrop of the margins. For the grid, $\alpha=15/255=0.0588$; on a pixel the line
covers whole ($a=1$), $D_{30}=434.7\times(1-0.9412^{30})=434.7\times(1-0.1622)=364.2$ after 30 frames, and after 150
frames $434.7\times(1-0.9412^{150})=434.7\times(1-1.1\times10^{-4})=434.7$, black.

Two paths took a grid line's stroke past the band, which began at the plot area's near edges themselves:

- **Half of a line at an edge.** `lineAt` centres a grid line, one CSS pixel wide, on the device pixels nearest its
  value (interfaces.md, Section 9.2). A line at the top or left edge thus lies half outside the plot area: at 2 device
  pixels to a CSS pixel it covers the whole device row or column just outside, at 1.5 three quarters of one, and at
  1.25 an eighth of one beside a band whose first device pixel was itself only partly painted. Every plot that keeps
  its axes has a grid line at its top edge (the top of the vertical range) and most at their left edge.
- **A step that ends a hair outside the edge.** The scope's vertical grid lines stand on the multiples of a tenth of
  the span counted from the trigger time, and with the trigger at a tenth of the span the line at the left edge came
  out at about $-10^{-14}$ of the plot area's width, which `lineAt` puts a whole device pixel left of the edge, outside
  the plot area at any pixel ratio, 1 included. The stroke was found by wrapping the canvas's drawing calls and
  comparing that column before and after each
  (`notes/framework/scripts_archive/kept_margins/left_column_diag.py`): it was `gridX`'s.

The margins are painted again when their texts change, as a change of scale changes the tick labels, which cleared
the dark line; it then grew again over the next frames. That is what the user saw. Five plots keep their axes: the
main page's scope and spectrum, the X-Y window, the Meters trend (all `plot.js`) and the lock-in's strip chart
(`lockin.js`). Every other plot paints its whole canvas at each draw, those that keep a picture too (the waterfall,
the zoom window's 3D view and the FRA page's decay views lay their kept picture again after `begin()`), so that
nothing can pile up there.

### 152.2 The fix

- **The band.** `band()`, in both classes, gives the band as whole device pixels from one CSS pixel before the plot
  area's near edges to one past its far ones; `begin()` paints it and `paintMargins` paints around it. A grid line at
  any of the four edges, at most half a CSS pixel and half a device pixel beyond it, now lies inside the band, which
  every frame paints again, so that a frame looks as a single draw does.
- **A value on the edge.** `gridX` and `gridY`, in both classes, put a value within $10^{-6}$ CSS pixel of an edge on
  the edge (`onEdge`), so that the line at the edge is drawn at the edge rather than a pixel outside it, on every plot
  drawn with them.

*Table 359. The sliver outside the plot area's top and left edges (device pixels from one CSS pixel outside the edge to
the edge's own; the darkest row or column, as the mean distance of its pixels from the backdrop's colour over the middle
half of the edge), after one draw with the margins painted afresh and after 150 more draws with the same axes, before
the fix and after it, at four pixel ratios, in a headless Edge. A pair of equal numbers means nothing piles up; 434.7 is
black. Script: `frontend/checks/kept_margins_render_check.py`.*

| Plot, edge, code | 1 | 1.25 | 1.5 | 2 |
|---|---|---|---|---|
| Scope, top, before | 0.0 → 0.0 | 34.7 → 71.1 | 0.0 → 434.7 | 0.0 → 434.7 |
| Scope, top, fixed | 0.0 → 0.0 | 55.5 → 55.5 | 19.1 → 19.1 | 26.0 → 26.0 |
| Scope, left, before | 0.0 → 434.7 | 0.0 → 434.7 | 0.0 → 434.7 | 0.0 → 434.7 |
| Scope, left, fixed | 0.0 → 0.0 | 1.7 → 1.7 | 19.1 → 19.1 | 26.0 → 26.0 |
| Spectrum, top, before | 0.0 → 0.0 | 34.8 → 71.3 | 0.0 → 434.7 | 0.0 → 434.7 |
| Spectrum, top, fixed | 0.0 → 0.0 | 55.7 → 55.7 | 19.1 → 19.1 | 26.0 → 26.0 |
| Spectrum, left, before | 0.0 → 0.0 | 0.0 → 259.8 | 0.0 → 434.7 | 0.0 → 434.7 |
| Spectrum, left, fixed | 0.0 → 0.0 | 1.7 → 1.7 | 19.1 → 19.1 | 26.0 → 26.0 |
| X-Y window, top, before | 0.0 → 0.0 | 34.4 → 77.8 | 0.0 → 434.7 | 0.0 → 434.7 |
| X-Y window, top, fixed | 0.0 → 0.0 | 61.8 → 61.8 | 19.1 → 19.1 | 26.0 → 26.0 |
| X-Y window, left, before and fixed | 0.0 → 0.0 | 0.0 → 0.0 | 0.0 → 0.0 | 0.0 → 0.0 |

After the fix the sliver holds, once, the part of the edge's grid line that lies outside the plot area, about the
grid's own 6 % of black at 2 device pixels to a CSS pixel ($0.0588\times434.7=25.6$, measured 26.0). Outside the X-Y
window's left edge nothing was drawn with the ranges the check sets. At 1.25 before the fix the top edge's sliver did
not reach black: its device row was half in the band, painted over in part at each frame, and settled where a frame's
partial repaint and its partial stroke balance.

![Figure 443](figures/framework_kept_margins_corner.png)

*Figure 443. The main page's scope at its plot area's top left corner, at 2 device pixels to a CSS pixel, after 150
draws with the same axes: (a) before the fix, a black line outside the top and left edges beside the light grey frame;
(b) after it, the frame and the edge's grid line alone. Screenshots of `frontend/checks/kept_margins_render_check.py`;
drawing: `scripts_archive/kept_margins/fig_kept_margins.py`.*

### 152.3 The checks

- `frontend/checks/kept_margins_render_check.py`, new: the scope, the spectrum and the X-Y window at 1, 1.25, 1.5 and
  2 device pixels to a CSS pixel, the sliver after one draw and after 150 (Table 359). Before the fix 16 of its 24
  measurements failed; after it all 24 pass, with no uncaught exception.
- `frontend/checks/lockin_units_check.js`: the strip chart's band begins a CSS pixel or more before the plot area's
  near edges and ends a CSS pixel or more past its far ones, and `onEdge` puts $-10^{-12}$ and $100+10^{-12}$ on the
  edges of a 100 px area and leaves 37.25 as it is; the lock-in page's own class cannot be fed a history in the render
  check.
- The 32 page checks pass, and `grid_lines_render_check.py`, `spectrum_margin_render_check.py` and
  `plot_readouts_render_check.py` pass in a headless Edge.
- `all_pages_render_check.py`, which starts an engine and a gateway, was run once: every page loaded without a script
  error, and its only failures are its count of the header's page links, ten, where the header has held eleven since
  the correlation page (Section 145): a reference the check did not follow, left as it is here.
