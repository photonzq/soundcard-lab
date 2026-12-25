### 153.5 The tiling as built

The user chose case T-a, the tiling (Section 151.5 records the same choice). With low-power drawing on, on a screen of
more than one device pixel to a CSS pixel, a plot is now drawn on five canvases laid over its own: the plot area's at
one pixel per CSS pixel, the four margins' at the screen's density, side by side with nothing between them to blend
(Figure 445). Without low-power drawing, or on a screen of one pixel per CSS pixel, nothing changed.

- **The plot classes.** `Plot` in `frontend/web/plot.js` and the lock-in page's own in `lockin.js` make the tiles
  (`split`) when `ScmDisplay.pixelRatio()` is below `ScmDisplay.screenRatio()`, the screen's density (`display.js`),
  and take them away when it is not. The plot's own canvas stays in the layout, not shown (opacity 0), and takes the
  pointer: the tiles (class `plot-tile`, `style.css`) let it through, so that no page's pointer handling changed. They
  lie right after the canvas, so that what a page lays over the plot later in the page (readouts, the zoom rectangle)
  stays above them. `layoutTiles` places them from the margins in force and the canvas's place in its parent, their
  edges on whole pixels of the screen, at every `begin()`: the plot area's tile inside the frame, the margins' around
  it with the frame's one CSS pixel. A plot drawn only on a change shows its tiles out of place if the layout moves
  its canvas without resizing it, until it draws again.
- **Three contexts.** `ctx` draws into the plot area's tile, `mctx` into the four margins' and `actx` into all five,
  each tile keeping what falls inside it (`fanContext`, one context standing for several); without tiles the three are
  the canvas's one context. The plot classes draw the tick labels, the units, a second axis's labels and the frame with
  `mctx`, at the screen's density; under `keepAxes` the frame is painted with the margins, when what they hold changes.
  The grid lines, the traces and the text inside the plot area stay on `ctx`, at low-power drawing's density; a stale
  line wider than the plot area goes to `actx`.
- **The pages' own margin drawing.** The main page's spectrogram colour bar and its scale (`app.js`, at the screen's
  density), the Filters page's sample axis above the plot area (`filters.js`) and the Nyquist pop-up's colour scale
  (`nyquist_popup.js`) draw with `mctx`; the 3D views' labels, which fall in the margins and the plot area alike
  (`Wf3d.drawLabels` from `waterfall.js` and `zoomspectrum.js`, and the FRA decay views' delays in `fra_decay.js`),
  with `actx`. The lock-in page's X-Y and polar plots, which lay their axes around a square inside the plot area, take
  no tiles (the option `tiles: false`); its strip chart does.

![Figure 445](figures/framework_plot_tiles_corner.png)

*Figure 445. The main page's scope at its plot area's top left corner with low-power drawing on, at 2 device pixels to
a CSS pixel: (a) as low-power drawing drew before, one canvas at one pixel per CSS pixel scaled up by the browser, the
labels and the frame soft; (b) in tiles, the margins with the labels and the frame at the screen's density, the plot
area's grid line still at one pixel per CSS pixel. Screenshots of `frontend/checks/plot_tiles_render_check.py`;
drawing: `scripts_archive/lowpower_text/fig_plot_tiles.py`.*

**The checks.** `frontend/checks/plot_tiles_render_check.py`, new, in a headless Edge at 1.25, 1.5 and 2 device pixels
to a CSS pixel with low-power drawing on: the scope, the spectrum and the spectrogram have their tiles, the margins'
at the screen's density within $10^{-5}$ and the plot area's at one pixel per CSS pixel, the plot's own canvas not
shown; the frame along the scope's left edge shows on every row of the middle half (121 rows at 1.25, 145 at 1.5,
193 at 2), so that no seam between the tiles opens; a pointer over the plot area gives the cursor's readout;
low-power drawing turned off takes the tiles away and on again makes them; all fourteen pages load with no uncaught
exception, the lock-in's strip chart in tiles and its X-Y and polar plots whole. All 82 of its checks pass. On a
screenshot at 2 the frame is a flat line at the grey that 16 % black over white gives (214 of 255) with sharp edges,
where before it was the browser's scaled-up line, a blurred ramp whose darkest grey is 204. The 32 page checks pass;
the lock-in
page's check, which records what the strip chart draws by putting a recorder in place of its context, puts it in
place of all three (`lockin_units_check.js`). `kept_margins_render_check.py`, `grid_lines_render_check.py`,
`spectrum_margin_render_check.py` and `plot_readouts_render_check.py`, which draw without low-power drawing, pass.
The pages' processor time with tiles was not measured beyond the synthetic plot of Section 153.2.
