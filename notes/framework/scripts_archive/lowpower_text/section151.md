## 151. Low-power drawing with the text at full resolution: margin strips cost little, a text layer over the plot area costs more than it saves

With low-power drawing every canvas is drawn at one pixel per CSS pixel (interfaces.md, Section 9.7), and on a screen
whose pixel ratio is above 1 the browser's compositor scales it up, so that the text softens with the lines (Figure
440). The user asked that the text stay at full resolution under low-power drawing, if that is simple to build and
costs little. A canvas has one resolution, so text at the screen's own pixels needs canvases of its own laid over the
plot. This section measures what such a layer costs, gives the design that keeps the cost low, and lists the cases.

### 151.1 Where the plots draw their text

`plot.js` draws the text of a plot in a few methods: the tick labels in `gridX` and `gridY`, the units in `frame`, a
second axis's labels in `marginText`, and inside the plot area `message`, `held`, `stale` and `zoomedMark`. Under
`keepAxes` the margins' text is collected as it is drawn and painted, with the margins' backdrop, only when it differs
from the last frame's (`paintMargins`; interfaces.md, Section 9.9); the plots that do not keep their axes paint
everything at every frame. About 40 plots on 17 page scripts are made with `Plot`; `lockin.js` has a `Plot` class of
its own with the same methods. Eight page scripts draw text themselves, 51 calls of `fillText`: the main page's cursor
readouts and the spectrogram's colour bar scale (`app.js`), the lock-in page's X–Y and polar plots with their own axes
(`lockin.js`), labels above the plot area on the Filters page (`filters.js`), the decade labels of the Nyquist pop-up
(`nyquist_popup.js`), and markers' and readouts' labels inside the plot area (`fra.js`, `polezero.js`,
`fra_decay.js`, and the 3D window's labels on its slices, `wf3d.js`). Most of the text is in the margins and goes
through `plot.js`'s own methods.

### 151.2 What a text layer costs

`scripts_archive/lowpower_text/text_layer_cost.py` measures it on a synthetic streaming plot, a canvas of 1300 by 800
CSS pixels redrawn 30 times a second with the backdrop and the plot area filled, a grid, a trace of 1300 points that
moves, 18 tick labels and two units, as `plot.js` draws a plot that does not keep its axes. It runs in a headless Edge
drawing and compositing on the processor (`--disable-gpu`, where Edge composites in its GPU process), at a device pixel
ratio of 2, and takes the processor time of all of Edge's processes over 8 s, so that the compositor's work counts as
well as the page's main thread; each case twice, the medians in Table 358 and Figure 441.

The compositor draws again, at each frame, every layer over the area that changed. A text layer the size of the plot
lies over the plot area, which changes at every frame, so it is blended at the screen's pixels at every frame though
its text has not changed: the GPU process went from 11.8 to 41.8 % of a core, and all of Edge from 86.9 % with
low-power drawing alone to 140.3 %, more than the 129.5 % at full resolution (which managed 27.3 of the 30 frames a
second). A readout redrawn on the layer at every frame added 3.9 % more. Strips over the margins lie outside the area
that changes: with the labels in them Edge took 94.2 %, the GPU process 13.1 %, and with a readout drawn in the canvas
80.5 %. Between the two rounds of a case the totals moved by up to about 7 % of a core (the strips with the readout came
out below low-power drawing alone, though they draw more), so the strips cost within the spread of a run. On a graphics
processor the compositing is the graphics processor's work, and either layer would cost little there; the software
path is the one in which low-power drawing matters.

*Table 358. A synthetic streaming plot (1300 by 800 CSS pixels, 30 frames a second, a trace of 1300 points, 20 texts)
in a headless Edge drawing and compositing on the processor at a device pixel ratio of 2: the processor time of Edge's
processes in % of one core, the medians of two rounds of 8 s, by `scripts_archive/lowpower_text/text_layer_cost.py`.*

| Case | Renderers | GPU process | Other | All of Edge | Frames a second |
|---|---|---|---|---|---|
| Full resolution, the text in the canvas | 96.0 | 29.2 | 4.3 | 129.5 | 27.3 |
| Low-power drawing, the text in the canvas | 74.1 | 11.8 | 1.1 | 86.9 | 30.1 |
| Low-power, the text on a layer the size of the plot at full resolution | 83.1 | 41.8 | 15.4 | 140.3 | 29.6 |
| The same, a readout redrawn on the layer at every frame | 94.4 | 47.3 | 2.5 | 144.2 | 29.3 |
| Low-power, the text on strips over the left and lower margins at full resolution | 80.8 | 13.1 | 0.2 | 94.2 | 30.1 |
| The same, a readout drawn in the canvas at every frame | 68.5 | 11.3 | 0.7 | 80.5 | 30.1 |

![Figure 441](figures/framework_text_layer_cost.png)

*Figure 441. The processor time of Edge's processes for the synthetic streaming plot of Table 358, stacked by process,
for each case. Limited: a text layer over the plot area costs the compositor more than low-power drawing saves; strips
over the margins cost within the spread of a run. Drawing: `scripts_archive/lowpower_text/fig_text_layer_cost.py`.*

### 151.3 The design: the margins' text on strips at the screen's own pixels

The design keeps the text's layers out of the area that changes at every frame (Figure 442):

- When a plot's pixel ratio is below the screen's (low-power drawing on a screen whose pixel ratio is above 1), the
  plot makes four canvases at the screen's pixel ratio over its margins, above, below, left and right of the plot
  area, in the canvas's parent, which it makes a positioned container as the zoom rectangle does (`plot.js`,
  `showRect`, the class `zoom-host`, the rectangle placed at the canvas's `offsetLeft` and `offsetTop`); pointer events
  pass through them.
- The margins' text, the tick labels of `gridX` and `gridY`, the units of `frame` and the labels of `marginText`, is
  collected as `keepAxes` collects it and painted into the strips only when it differs from what they hold, for the
  plots that do not keep their axes too; the canvas paints its margins' backdrop and no text.
- Text inside the plot area, `message`, `held`, `stale`, `zoomedMark` and what pages draw there, stays on the canvas at
  one pixel per CSS pixel: a layer over the plot area is what Table 358 shows to cost more than it saves.
- Pages that draw margin text themselves (the main page's colour bar scale, the Filters page's labels above the plot
  area, the lock-in page's X–Y and polar plots, the Nyquist pop-up's decade labels) move it to `marginText` or a
  method like it, page by page; `lockin.js`'s own `Plot` class takes the same change.
- Without low-power drawing, or at a screen's pixel ratio of 1, no strips are made and nothing changes.

Two things need care. The strips have to follow the canvas when the layout moves it without resizing it, as when a
panel above it folds: their places are checked at each frame the plot draws, as the zoom rectangle's are when it is
drawn, and the `ResizeObserver` that resizes the plot moves them too; a plot that draws only on a change would show its
strips out of place until it draws again. And the page checks in Node run with a pixel ratio of 1, where no strips are
made, so they need a case with low-power drawing at a pixel ratio of 2. The work is in `plot.js` and `lockin.js`'s
`Plot`, with the five page scripts that draw margin text themselves.

![Figure 442](figures/framework_lp_strips_flow.png)

*Figure 442. Low-power drawing with the margins' text at the screen's own pixels: the plot's canvas, at one pixel per
CSS pixel, takes the data, the grid and the text inside the plot area; the tick labels and the units go to four strips
over the margins, painted only when they change; the compositor scales the canvas up and lays the strips over the
margins, outside the area that changes at every frame. Limited: the margins' text is sharp at little cost, the text
inside the plot area stays soft. Drawing: `scripts_archive/lowpower_text/fig_lp_strips_flow.py`.*

### 151.4 The cases for the user

- **S-a. Margin strips (Section 151.3).** The tick labels and units at full resolution under low-power drawing, at a
  cost within a run's spread when drawing on the processor; the text inside the plot area stays soft. Work in
  `plot.js`, `lockin.js`'s `Plot` and five page scripts.
- **S-b. A text layer over the whole plot.** Every text sharp, but in software compositing 140.3 % of a core against
  86.9 % for low-power drawing alone and 129.5 % at full resolution (Table 358); it pays only where the browser
  composites on a graphics processor, where low-power drawing itself saves little.
- **S-c. The labels as page text** (HTML elements laid over the canvas) instead of canvas text. The browser draws them
  at the screen's pixels, and elements over the margins only would cost as strips do; but each change of a label lays
  out the page's elements again, the label thinning (`roomX`, `roomY`) and the 51 `fillText` calls of the page scripts
  would be written anew, and it is more work than S-a for the same result.
- **S-d. S-a with CSS anchor positioning**: the strips tied to the canvas by `anchor-name` and `position-anchor`, so
  that they follow any move of the layout without script (in Chrome and Edge since version 125, Firefox 147 and Safari
  26, by MDN's browser compatibility data, <https://github.com/mdn/browser-compat-data>,
  `css/properties/anchor-name.json` and `css/types/anchor.json`); a browser without it would fall back to S-a's offsets.
- **As it is**: low-power drawing softens the text with the lines.
