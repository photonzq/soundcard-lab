### 156.9 The spectrogram drawn by WebGL2, a prototype: every row shown and fast colour changes, no processor time saved

The user asked for a prototype of case D4 first, the main page's spectrogram drawn as maia-sdr draws its waterfall
(Section 156.6), built in a worktree of its own, with the design questions put to the user. What stays as decided in
Section 156.6: the rows arrive and are kept as now (`sgAddRows`, `sg.rows`); each row is reduced to the plot's pixel
columns as now, the largest bin of each column (`sgColumns`); the reduced levels, not colours, go into a ring texture
of $F$ columns by `cap` rows with one `texSubImage2D` a row; each draw is one rectangle whose fragment shader finds its
row from the ring's newest row and turns the level into a colour by Top, Bottom, the offset, the linear rule and a
colour-map texture, as `sgPaintRow` does; `failIfMajorPerformanceCaveat`, a lost context, or textures smaller than $F$
by `cap` keep the present drawing. Four questions are left.

- **Where the prototype lives, and its default.** (a) In the main page itself, as a choice of the spectrogram's
  drawing (Automatic, 2D, WebGL), on a branch in a new worktree, measured with `sgram_draw_bench.py`'s method against
  the present drawing; the default 2D, so that nothing changes until the user picks WebGL. (b) The same with the
  default Automatic: WebGL where the browser draws it on a graphics processor, else 2D. (c) A page of its own in
  `scripts_archive`, drawing the same rows both ways, for the measurement only; no change to the program.
- **What draws over the picture.** Today the copy, the grid lines, the break ticks, the cursor and the frame go onto
  one 2D canvas in that order (`drawSpectrogram`). With the picture in a WebGL canvas: (a) the WebGL canvas under the
  plot's 2D canvas, which then stays transparent over the plot area and draws the grid, the ticks and the cursor as
  now; the least work, but the browser blends the 2D canvas over the WebGL one at every frame, the cost Section 151.2
  found for overlapping layers. (b) The grid lines and the break ticks drawn by WebGL too, at the tick positions the
  page computes, the 2D canvas kept to the margins as Section 153's tiles keep them, and the cursor as a thin element
  of its own: nothing blended, more work. (c) The prototype with (a), the blending measured, (b) only if it costs.
- **Rows into pixel rows.** The history's 938 rows at the defaults fall into $h$ device pixel rows. (a) The nearest
  row for each pixel row, as the present copy draws: the same picture as now, short events still showing in about
  $h/938$ of the draws (Section 156.6). (b) The largest level of the rows in each pixel row, about $938/h$ texture
  reads a pixel, as `sgColumns` takes the largest bin of each column: no event lost, a picture that differs from the
  present one where rows differ within a pixel row. (c) A choice between the two.
-  **The worktree.** A new worktree on a branch `webgl-spectrogram` from main, outside Drive (for example
  `scm-wt-webgl-spectrogram` in the user's home folder), the shared checkout left alone; merged to main when the user
  accepts the prototype, then the worktree, the branch and any build folder removed.

Chosen without a question, as conventions: the levels as R32F read with `texelFetch` (exact, $4F$ bytes a row; R16F
would halve the upload and round levels between 64 and 128 dB to 1/16 dB); the picture stepping with each message as
now (maia-sdr's smooth scrolling between messages would draw at every display frame, twice the draws at a 60 Hz
display, for a step of about one pixel row at the defaults); the frequency axis and the plot's size reducing and
uploading every kept row again, as they repaint it now.

**The user's choices.** The prototype lives in the main page, its default Automatic: WebGL2 where the browser draws it
on a graphics processor, the present 2D drawing elsewhere, with 2D and WebGL as the other choices. The grid lines and
the break ticks are drawn by WebGL too, the 2D canvas kept to the margins as Section 153's tiles keep them, and the
cursor is a thin element of its own, so that nothing is blended over the picture. Each pixel row shows the largest level
of the rows that fall into it. The work is on the branch `webgl-spectrogram` in a worktree of its own,
`scm-wt-webgl-spectrogram` in the user's home folder, removed with its branch once merged.

**The prototype as built.** `frontend/web/sgramgl.js` makes the plot area's WebGL2 context and stands for its 2D
context: the 2D calls the page makes there are recorded, lines and filled rectangles as triangles of their colour drawn
by WebGL over the picture in the order made (the grid, the break ticks, the pin mark, the boxes behind "held" and the
stale line), and text goes to a 2D canvas laid over the plot area, shown only in a draw that wrote text ("no data",
"held", the stale line), so that while rows stream nothing is blended over the picture. `plot.js` gained `useGl`: the
plot then keeps Section 153's tiles at any density, its plot area's tile the WebGL canvas. In `app.js` each kept row is
reduced as for the 2D canvas (`sgReduce`, the same reduction as `sgPaintRow`'s) into its slot of a texture of $F$
columns by `cap` rows (R32F); the rows given since the last draw are uploaded at the draw, one `texSubImage2D` for each
run of neighbouring slots, as maia-sdr uploads its lines; the colour map's 256 colours are a 256 by 1 texture. The
picture's fragment shader takes, for each pixel, the rows whose centres fall into its pixel row (the nearest row where
none does), the largest level among them, and the colour by `sgPaintRow`'s rule, Top, Bottom and the offset or the
linear scale, so that a change of the colour scale or the colour map changes uniforms and the 256 colours only. The
cursor is two dashed elements one CSS pixel wide. The Settings dialog's Display section holds Spectrogram drawing,
Automatic, 2D canvas or WebGL (`display.js`, `gl`); Automatic asks for WebGL2 with `failIfMajorPerformanceCaveat`. A
lost context, or a picture larger than the textures allow, goes back to the 2D drawing (interfaces.md, Section 9.14).

**What the checks found.** `frontend/checks/sgram_gl_render_check.py` draws the main page's spectrogram both ways in a
headless Edge, served without an engine or a gateway and fed made-up rows through the page's own handling. With the
graphics processor allowed, Automatic took WebGL. For rows whose levels depend on frequency only, the plot area drawn by
WebGL and by the 2D canvas did not differ in any pixel by more than 8 of 255 (the largest difference 0); the whole plot
differed in 1.24 % of its pixels, all along the frame, whose translucent line lies over the plot colour in the margins'
tile instead of over the picture. One row at the top of the colour scale among floor rows, moved a row a draw past the
frame, showed in all 17 WebGL draws and in 4 of 17 by the 2D canvas ($h/\mathrm{cap} = 0.21$). The text canvas showed
with "no data" only; the cursor's two lines sat at the pointer and went with it; a lost context (`WEBGL_lose_context`)
went back to the 2D drawing, which went on drawing. With the drawing on the processor, Automatic drew in 2D and WebGL
drew with the software renderer the same picture as the 2D canvas (the largest difference 2 of 255). The page checks in
Node (`display_check.js`, `settings_check.js`, `page_logic_check.js`, `generator_page_check.js`) pass; without WebGL2
there they test the 2D path as before.

**What it found that was not looked for.** The plot area's outermost device pixels lie under the frame in the margins'
tiles, as with Section 153's tiles; the newest rows, about $\mathrm{cap}/h$ of them (4.8 rows, 51 ms, at the defaults in
the 1400 by 900 window), lie under the frame's line, where the 2D canvas shows them through it. Drawing the picture into
the tile's own rectangle inside the frame would show them, at the price of a picture one pixel smaller each way than the
2D canvas's; this is left to the user.

**What it costs, measured.** `scripts_archive/webgl2d_prototype/sgram_gl_bench.py` repeated Section 156.6's
measurement with the graphics processor allowed, the same page drawn both ways in Table 375's three windows (one run of
three rounds of 10 s; the medians, and the rounds' totals in brackets):

- **The stream** at the defaults, Edge's processes: in the 1400 by 900 window at a pixel ratio of 1, 24.5 % of a core
  in 2D (25.2 to 27.5) and 24.2 % with WebGL (21.7 to 26.3); at a ratio of 2, 36.0 % (20.2 to 45.2) and 44.9 %
  (44.9 to 48.6); in the 2560 by 1350 window, 39.3 % (29.8 to 44.1) and 47.1 % (43.5 to 54.3), the GPU process taking
  27.4 % against 18.2 %.
- **A row:** 38.5, 81.7 and 67.0 µs in 2D; 14.8, 39.8 and 42.3 µs with WebGL, the reduction and the copy into the
  texture's mirror, the upload waiting for the draw.
- **The draw after a change of the colour map:** 29.6, 91.9 and 97.3 ms in 2D, every kept row coloured again; 2.7, 3.3
  and 3.1 ms with WebGL.
- **A draw's own script:** 0.7, 1.0 and 0.9 ms in 2D; 1.2, 1.4 and 1.4 ms with WebGL, the recording of the grid and
  the marks included.

The first version drew each recorded line and rectangle with an upload and a draw call of its own and uploaded each row
as it came; in a run of its own it took 49.2, 33.0 and 30.9 % of a core against the 2D canvas's 33.5, 35.4 and 24.9 %.
The two runs' figures for the same 2D drawing differ by up to 1.6 times, the computer's other work showing through, so
that only a difference beyond that spread counts.

On this computer, whose browser already draws its 2D canvases on the graphics processor (Section 156.6), the WebGL
drawing therefore saves no processor time: it is level with the 2D canvas in the smaller window at a ratio of 1 and
takes a fifth to a quarter more in the others, the extra in the GPU process. What it gains is the picture, every row
shown; the colour scale's changes, about 3 ms instead of 30 to 97 ms, so that a long frame goes; and the rows, half the
time or less in the page's thread. It would save time on a browser that draws its 2D canvases on the processor but
WebGL on a graphics processor, which this computer cannot show. With Automatic as the default, as chosen, the program
would take WebGL wherever a graphics processor is, at this cost; whether the default stays Automatic when the branch is
merged is the user's to confirm.
