## 181. The decay views can be drawn by the 3D waterfall's WebGL renderer; what is missing is the glue around it

The user asked whether the FRA page's decay views (Section 122) can share the WebGL rendering engine of the 3D
waterfall window (Sections 156.11 to 156.13). This section reads the code of both: what they share already (181.1),
what the decay views lack (181.2), and three ways for the user to choose from (181.3).

### 181.1 The decay views and the 3D waterfall already draw the same model

- *The decay views* (`fra_decay.js`): the sliding window, the cumulative spectral decay and the burst decay draw a fixed
  stack of 2 to 401 slices that the gateway computes (`kMaxSlices` in `gateway/src/decay_views.cpp`; the cases of
  Section 122.7 take 51 slices for the sliding window and the cumulative spectral decay, and 201 for the burst decay).
  They draw it in the oblique view of Section 80 with `wf3d.js`: `Wf3d.stack`'s repaint draws every slice again, back
  to front (design A of Section 80.3), into a picture that is kept until a setting or the size changes. They take
  `Wf3d.geometry` at the zoom spectrum's angle of 45° and slice height of 0.55, `Wf3d.drawFloor` and
  `Wf3d.drawLabels`, a column map of their own for the logarithmic frequency grid in the shape that `Wf3d.columns`
  gives, and the slices' delays as labels at the right. Where the plot's height holds fewer slices 2 CSS px apart than
  the stack has, they draw every s-th (Section 122.8). All of it is drawn on the processor into a 2D canvas.
- *The 3D waterfall window* (`waterfall.js`) draws the same model by WebGL2 when the display setting allows it.
  `Wf3dGl.renderer` (`wf3dgl.js`) takes each slice's levels, reduced to the plot's columns by `Wf3d.levels`, into a
  ring texture and draws the slices in the same `Wf3d.geometry` (the oblique view) or through a camera (the
  perspective view), on a plot area that `plot.useGl` makes a WebGL canvas through `SgramGl.area` (`sgramgl.js`). It
  reads the scale, the look and the geometry as the 2D drawing's objects: the scale's top, bottom, offset, floor and
  linear flag, and the look's fill or lines, its colours by level or the line's, and its background, line and marker
  colours.

The decay views' scale and look are objects of those shapes (a filled look in the line's colour), and their column map
has the shape that `Wf3d.levels` reads. So the renderer can be shared as it is. What the decay views lack is the glue
that the waterfall window keeps around the renderer.

### 181.2 The glue lives in the waterfall window and is not a module

In `waterfall.js` the WebGL glue of the oblique view takes about 170 lines (its sections "the drawing by WebGL2" and
"labels as page text over the plot area drawn by WebGL"), and the perspective view about 215 more. The glue does four
things:

- It chooses between WebGL and the 2D canvas from the display setting `wf` (`display.js`). Automatic takes WebGL2 where
  the browser draws it on a graphics processor, as it asks the browser to refuse a major performance caveat, and
  otherwise the 2D canvas. The probe, `SgramGl.available`, is run once and its result cached. After a lost context, a
  renderer that cannot be made, or a ring larger than the browser's textures allow, the window draws in 2D until the
  display setting changes.
- It makes the renderer again for a new context, fills its ring again when the geometry, the columns or the slices
  change, and pushes new slices.
- It records the oblique view's floor under the slices, as the 2D drawing lays it.
- It writes the labels: WebGL draws no text, so the labels inside the plot area become page text (a pool of spans)
  and those in the margins go to the margins' canvases, through a stand-in for the plot's 2D context.

The FRA page already loads `display.js`, `plot.js` (with `useGl`), `wf3d.js`, `colormaps.js` and `capture.js`, but not
`sgramgl.js` and `wf3dgl.js`. `capture.js` already takes a WebGL plot area and the page text marked over it (Section
170.13), so a picture of the decay views would work either way. The zoom spectrum window's 3D view (Section 99.9) draws
on the processor with `wf3d.js`, as the decay views do, and is in the same position.

The glue is where the WebGL drawing has needed fixes of its own. Of the four correctness cases of the WebGL drawing's
review (`webgl_drawing_review.md`), two lay in the glue around a renderer: case 3, the first frame after a switch to 2D
in the main page's spectrogram, and case 4, the ring's key after the settings come back, in the waterfall window's
`glAdd`. Case 2, a retired plot area's late loss of its context, was fixed inside `SgramGl.area`, which the decay views
would share either way. The review left one more case of the glue open for the user's decision: when the ring is
larger than WebGL's textures, the waterfall window draws one frame with an empty plot area before the 2D drawing
follows (`glFill`).

What WebGL would buy the decay views has not been measured. Section 157 measured the waterfall drawing a stream at 30
frames a second (Table 376). In the window of 1400 by 900 pixels at a pixel ratio of 1, the processes that hold the page
took 9.8 % of a core with the graphics processor against 33.2 % with the drawing on the processor. Edge as a whole took
0.58 to 0.69 of its time on the processor in the three windows measured. The decay views' stack is static: it is
painted once when a setting or the size changes and then kept, so the cost that matters is one repaint of the slices
drawn, at most 401 and no more than the plot's height holds, and that repaint has not been timed. The other gains are
the perspective view, which only the WebGL drawing has, and a look the same as the waterfall's.

### 181.3 Three ways, for the user to choose

Table 413 sets the three ways side by side, and Figures 530 to 532 draw them.

*Table 413. Three ways for the decay views to share the 3D waterfall's WebGL renderer: what changes, what the decay
views gain, and what each costs.*

| Way | What changes | What the decay views gain | What it costs |
|---|---|---|---|
| (a) The glue copied into the decay dialog | `fra_decay.js` gains the oblique view's glue (about 170 lines, as `waterfall.js` has it); `fra.html` loads `sgramgl.js` and `wf3dgl.js` | The WebGL drawing as the display setting chooses, the 2D drawing as now where WebGL cannot draw; the perspective view only with its camera code copied too (about 215 lines more) | Two copies of the glue, every later fix made in both; the decay views' checks extended to the WebGL drawing |
| (b) The glue moved into a module of its own | A module for a 3D view of slices (the choice and the fallback, the renderer, the ring, the floor, the labels, the perspective view as an option), used by `waterfall.js`, `fra_decay.js` and later `zoomspectrum.js`; `waterfall.js` keeps its stream, ranges and side panel, and `fra_decay.js` its thinning of the slices, its column map, its delay labels and its cursor | As (a), and the perspective view with the waterfall's camera; the zoom spectrum's 3D view can follow with little more | The largest change: the waterfall window reworked, and its five checks (`waterfall_page_check.js`, `waterfall_render_check.py`, `wf_gl_render_check.py`, `wf_capture_check.py`, `sgram_gl_render_check.py`) to pass again |
| (c) As now | Nothing | Nothing | The stack painted on the processor at each repaint; no perspective view |

![Figure 530](figures/framework_decay_gl_copy.png)

*Figure 530. Way (a): the waterfall window's WebGL glue copied into the decay dialog around the shared renderer; the 2D
drawing stays as the fallback, and every later fix of the glue must be made in both copies. Drawing:
`scripts_archive/decay_gl/fig_decay_gl_designs.py`.*

![Figure 531](figures/framework_decay_gl_module.png)

*Figure 531. Way (b): the glue moved into a module of its own that the 3D waterfall, the decay views and later the zoom
spectrum's 3D view use, with the perspective view for each; the waterfall window is reworked and its checks run again.
Drawing: `scripts_archive/decay_gl/fig_decay_gl_designs.py`.*

![Figure 532](figures/framework_decay_gl_none.png)

*Figure 532. Way (c): the decay views as now, painted on the processor into a picture kept until a setting or the size
changes; no WebGL drawing and no perspective view. Drawing: `scripts_archive/decay_gl/fig_decay_gl_designs.py`.*

The recommendation is (b). The glue is most of the work in (a) and (b) alike. Copied, it would leave two versions to
keep in step, and the glue is where the WebGL drawing has needed its fixes, which a copy would then miss. One module
gives the decay views, and later the zoom spectrum's 3D view, the waterfall's drawing with its fixes and its
perspective view, at the price of reworking the waterfall window once and running its checks. Way (a) suits a quick
trial on the decay views alone, and (c) costs nothing and keeps the decay views as they are.
