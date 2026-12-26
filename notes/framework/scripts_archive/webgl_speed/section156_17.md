### 156.17 The WebGL code made faster: the margins drawn only when they change, and five smaller cuts

The user chose to build items A to E and G of Section 156.16. What was built, what the checks found, and what the
measurements before and after show:

- **A. The margins drawn only when they change** (`plot.js`, `marginRecorder`). When a plot is drawn in tiles, with
  WebGL (the spectrogram, the 3D window) or under low-power drawing, its `mctx` records the properties set and the
  methods called on the margins during a draw instead of drawing them; at the end of the task (a microtask the first
  record queues) the record is compared with the one last drawn, and the four margin canvases are drawn again, in
  order, only when it differs. A frame whose margins hold what they held changes the plot area's canvas alone, and no
  margin call is made four times through the fan of the tiles. Calls that answer (`measureText`, the gradients and
  patterns) go to the top margin's canvas at once, a font set there too; a draw that records nothing for the margins
  (a plot that keeps them, Section 152) leaves them; tiles laid out again are drawn whole at the next draw. Nothing in
  the pages changed: the spectrogram's colour bar, its labels, the units, the frame and the grid's labels are simply
  recorded as before and found the same. `lockin.js`'s own tiles are as they were.
- **B. The recorder without allocations** (`sgramgl.js`). The path is kept in three arrays reused from draw to draw,
  the dash pattern is read once when it is set, a colour with its opacity is kept by its text, and `save` copies the
  state field by field: a draw makes no array for a point, a segment or a colour.
- **C. The picture shader's arithmetic.** The first row's slot is found once and each further read steps one slot back
  with a wrap, in place of an integer remainder for each read; the divisions by the tile's scale and by the area are
  products by reciprocals passed as uniforms.
- **D. Fewer calls to the GPU process.** The solid triangles and the picture's rectangle have vertex array objects
  made once; each uniform is sent only when its value differs from the one last sent; the solid triangles go into a
  buffer kept as large as it has been, by `bufferSubData`.
- **E. One copy less a row.** `rowTarget(slot)` gives the page the row's place in the texture's store, and `sgReduce`
  writes into it.
- **G. The 3D window's lines** (`wf3dgl.js`). A segment between two columns is a strip of four vertices, parted from
  the next by the primitive restart index (`drawElementsInstanced`, an index buffer made when the columns change), where
  it was six vertices of two triangles: the same two triangles, so the same pixels, with four vertices and eight texture
  reads a segment in place of six and twelve. Each slice's ring slot is found by one subtraction and a wrap instead of
  an integer remainder for each vertex.

**What the checks found.** The 32 page checks in Node pass, and eight render checks in a headless Edge with the
graphics processor allowed: the spectrogram drawn by WebGL against the 2D canvas (`sgram_gl_render_check.py`, 20
checks: the steady picture the same in every pixel within 8 of 255, the whole plot different in 0.03 % of its pixels,
the lines 0.17 and 0.34 CSS pixels from the axis's place for their frequencies, the event row in every draw); the 3D
window drawn by WebGL (`wf_gl_render_check.py`, 37 checks), whose oblique view differs from the 2D canvas's in 4.920 %
of the pixels by more than 8 of 255 and in 0.328 % by more than 40, as before the change (Section 156.13: 4.92 % and
0.33 %), so that the lines' strips draw the same picture; the 3D window in 2D (`waterfall_render_check.py`, 22); the
tiles (`plot_tiles_render_check.py`, 82), whose frames and margins the recorder now draws; the kept margins
(`kept_margins_render_check.py`, 25), whose margins look the same after 150 draws as after one; the FRA page's decay
views (`fra_decay_render_check.py`, 21); the zoom window's 3D view (`zoomspectrum_render_check.py`, 9); and the Nyquist
pop-up, whose colour scale lies in a margin (`nyquist_popup_render_check.py`, 44 checks).

**What it costs now.** The comparison after the change was not run: the user set the benchmark aside for now.
The run before it, on main c08021c5 with Section 156.9's method and windows, is kept for that comparison
(`research_records/webgl2d_prototype/local/before_sgram.json` and `before_wf.json`, not in the repository;
`compare_bench.py` sets an after run beside it). In that run the spectrogram's stream took Edge's processes 25.9, 24.2
and 32.6 % of a core with the 2D canvas and 30.2, 24.7 and 30.4 % with WebGL in the three windows, single rounds
ranging from 17.9 to 45.0 % and the first window's page taking 16 % even idle, so that the two drawings did not differ
beyond the spread; a row took 29.0 to 52.7 µs in 2D and 14.5 to 15.5 µs with WebGL, the draw after a change of the
colour map 17.6 to 59.2 ms and 1.6 to 2.3 ms, and a draw's own script 0.7 to 0.9 ms and 0.9 to 1.3 ms. The 3D window
took 28.4, 100.7 and 60.3 % of a core drawn on the processor and 30.5, 31.1 and 29.4 % with the graphics processor
allowed, where it draws by WebGL, its renderers 10.1 to 11.1 % and the GPU process 16.7 to 19.3 %. What A to G change
in these figures is for the run after.
