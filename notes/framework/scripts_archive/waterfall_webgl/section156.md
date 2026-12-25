## 156. The 3D waterfall drawn by the graphics processor: a WebGL2 framework from two open-source waterfalls (design)

The user asked for the plan's WebGL drawing of the waterfall to be worked out, with open-source implementations as
references, for computers with graphics processors and for remote operation from a Raspberry Pi, which the program
stresses. Section 80.3 (design D, Figure 207) and Section 150.4 (case D) state the idea in a paragraph: the levels kept
in a texture, one row uploaded for each slice, and every slice drawn at every frame with a depth test. This section
reads two open-source waterfalls in full (Section 156.1, Table 373), sets out the framework for this program's 3D
views (Section 156.2, Figure 467), its cost (Section 156.3, Eq. 554), what it means for remote operation and for a Pi
(Section 156.4), and the cases for the user (Section 156.5, Table 374). Section 156.6 then compares maia-sdr's way of
drawing with the main page's spectrogram, and separates what such drawing would save from the bytes that cross the
link (Eq. 555, Table 375, Figure 468). Nothing is built.

### 156.1 Two open-source waterfalls, read in full

- **jo-m/waterfall-plot-webgl** (<https://github.com/jo-m/waterfall-plot-webgl>, MIT licence; `js/waterfall.js` and
  `shaders/line.vert.js` read) is the simple 3D waterfall: WebGL 1, a perspective camera, the newest 50 spectra of the
  Web Audio analyser, one every 1/15 s. Each new spectrum becomes two vertex buffers, made with `bufferData`: a line
  strip of its points and a "stripe", a triangle strip from each point down to zero; the oldest pair is deleted. Each
  frame clears the colour and the depth, then draws from the oldest spectrum to the newest, each stripe and then its
  line, placed in depth by a uniform: its place plus the time since the last spectrum over the interval, so that the
  stack slides smoothly between spectra. The stripes, drawn in the background's colour, hide what lies behind them in
  painter's order, as the 2D drawing's lines look does (`Wf3d.styles`). The lines go through `gl.lineWidth`, which
  many systems hold to one pixel.
- **maia-sdr's WebGL2 waterfall** (`maia-wasm/src/waterfall.rs` of <https://github.com/maia-sdr/maia-sdr>, maia-wasm
  0.7.2, MIT or Apache-2.0) is a 2D waterfall, read for how the levels reach the graphics processor. The levels
  (the logarithm of the power, the factor 10 applied in the shader) are kept in an array and in a half-float (R16F)
  texture of a fixed number of lines used as a ring. Each frame uploads only the lines written since the last frame
  (`texSubImage2D`), in two parts when the ring wraps. The vertex shader moves the picture by a uniform, the newest
  line plus a fraction found from the time since the last spectrum and the measured line rate, so that it scrolls
  smoothly. The fragment shader reads the level, scales it by two uniforms and looks its colour up in a colour-map
  texture, so that a change of the range or of the map uploads nothing.

Other WebGL spectrograms exist that this section did not read: the 2D ones of calebj0seph/spectro and
bastibe/WebGL-Spectrogram, and the Three.js version of the first waterfall (jo-m/waterfall-plot).

*Table 373. The two open-source WebGL waterfalls read for this section, and what the framework of Section 156.2 takes
from each.*

| Waterfall | What it draws | How the levels reach the graphics processor | How it hides what lies behind | Taken | Left |
|---|---|---|---|---|---|
| jo-m/waterfall-plot-webgl (MIT) | 3D, 50 spectra, perspective | Two vertex buffers made for each spectrum, the oldest deleted | Painter's order, a stripe in the background colour under each line | The stripe under the line; a smooth slide between slices (as a choice) | A buffer made and deleted for every slice; lines through `gl.lineWidth` |
| maia-sdr, maia-wasm (MIT or Apache-2.0) | 2D, one line per spectrum | One R16F texture as a ring, only the new lines uploaded each frame | None needed (2D) | The ring texture with partial uploads; scale and colour map as uniforms and a texture | The half-float format (R32F read with `texelFetch` instead, Section 156.2) |

### 156.2 The framework

Figure 467 shows the path. What reaches the page stays as it is; what changes is who draws.

- **The rows and the slices, as now.** The rows come from the gateway over the page's connection; the window keeps each
  slice's bins (`waterfall.js`) and reduces a slice to the plot's pixel columns as now (`Wf3d.columns`, the largest bin
  in each column, or two bins interpolated where a bin is wider than a column), $O(L+M)$ operations for $L$ bins and
  $M$ columns.
- **A ring texture of levels.** One texture of $M$ columns by $N$ rows, $N$ the slices kept (`shown` and `spill`), in
  the format R32F: the level of each column in dB with the calibration offset added (`sc.off`), or NaN where there is
  none. Each message uploads its new slices' rows with one `texSubImage2D`, two where the ring wraps. A change of the
  columns (the window's size, a frequency zoom, the angle that sets the slices' width) uploads every slice kept, once.
  A second texture of $N$ bytes marks the slices that follow a break. R32F is read with `texelFetch`, which needs no
  filtering; WebGL2 filters a 32-bit float texture only with an extension (`OES_texture_float_linear`), and in the half
  floats of maia-sdr a level whose size lies between 64 and 128 dB would be rounded to 1/16 dB, which the 32-bit
  format avoids at twice the upload.
- **The vertex shader.** One strip of $2M$ vertices drawn $N$ times (`drawArraysInstanced`), once for the fills and
  once for the lines. Vertex $c$ of instance $k$ reads the level of column $c$ in row $(h - k) \bmod N$ of the ring, $h$
  the newest, and turns it into a height by the scale in force, the dB rule or the linear one of Eq. (301), as
  `Wf3d.heights` does now, with Top, Bottom, the floor and the offset as uniforms: a change of scale draws the next
  frame with nothing uploaded. It places the height: for today's oblique view at $x = L + (n-1-k)\,\Delta x + c + 0.5$
  and $y = y_0 + k\,\Delta y - h_c\,h_s$ in the picture's device pixels (`Wf3d.geometry`, `drawSlice`), turned into clip
  coordinates by the plot area's size; for another view through a camera's matrix (case D3). A fill's two vertices of
  a column lie at the curve and on the slice's baseline. A line's two lie half its width on either side of the curve,
  across the curve's direction found from the neighbouring columns, so that a line of 2 or 3 device pixels (the 2D
  drawing's $\max(1, \mathrm{round}(\mathrm{dpr}))$) is drawn as triangles: WebGL's lines are one pixel wide on most
  systems.
- **The fragment shader.** The colour as `Wf3d.styles` gives it now: one colour (the channel's for the line, 15 % of
  it over the background for the fill); by level, the colour map at the fragment's share of the slice's height, which
  the triangles interpolate from their vertices as the 2D drawing's vertical gradient does, the fill at 40 %; the
  background for the lines look; the marker colour for a slice after a break. The colour map is a texture of
  $256 \times 1$ from `colormaps.js`.
- **Hiding.** A depth test: each slice at its place in depth, the front one nearest, the fills pushed back a little
  (`polygonOffset`) so that a slice's own line stays on top of its fill. The slices are drawn from the front to the
  back, so that the graphics processor skips the fragments already hidden. The depth test replaces the painter's
  order of the first waterfall and the Destination Over of the 2D drawing, with the same picture.
- **The canvases.** The plot area is a canvas of its own with a WebGL2 context, and the margins are the 2D tiles of
  Section 153 at the screen's density, for the 3D views always rather than only under low-power drawing: the frequency
  labels, the level scale and the units are drawn into the margins (`mctx`) as now. The times at the slices' right
  ends, which can fall inside the plot area, become a few positioned elements of page text over it, since a 2D canvas
  laid over the WebGL canvas would be blended at every frame (Section 151.2). The plot box crops the picture as the
  user chose (Section 142.5): the viewport is the plot area. The plot's own canvas keeps the pointer, as with the tiles
  now.
- **What it keeps of the 2D drawing.** The newest slice at the back; filled slices, or lines with their hidden parts
  removed; colour by level as a vertical gradient through the colour map from each slice's baseline to its full
  height (Section 80.7); logarithmic or linear frequency and level axes with Top, Bottom and the floor, and the Ranges
  panel's X, Y and Z (the columns as now, the levels' scale as uniforms, the slices drawn as the instances); the pile
  past the front kept until the whole of its drawing has left the box (`Wf3d.spill`, through the margins), and the
  drop reports counting only the slices that can show in the box (`Wf3d.shown`, Section 142.5), the scene drawn
  larger than the box and the viewport or a scissor at the box cropping it; the slices fed by the main page's rows
  (interfaces.md, Section 35), and in the zoom window one row for each record; the plot area's pixels per CSS pixel
  following low-power drawing (`ScmDisplay.pixelRatio()`).
- **Each frame.** The new rows uploaded, if any; a few uniforms; two instanced draws and the floor's lines. The main
  thread's share becomes the calls, not the pixels.
- **Without WebGL2, and a lost context.** The context is asked for with `failIfMajorPerformanceCaveat`, which yields
  none where the browser would draw WebGL on the processor (SwiftShader, llvmpipe), as it yields none without WebGL2;
  the 2D drawing of Section 150 then runs as now. A lost context (`webglcontextlost`) hands the drawing to the 2D path
  until it is restored (`webglcontextrestored`), when the programs and textures are made again and the kept slices
  uploaded.
- **Where.** `wf3d.js` is shared by the 3D window (`waterfall.js`), the zoom window's 3D view (`zoomspectrum.js`) and
  the FRA page's decay views (`fra_decay.js`). The WebGL drawing becomes a second renderer in `wf3d.js`, beside the 2D
  one, for all three.
- **The checks.** The page checks in Node have no WebGL and keep testing the 2D path (`waterfall_page_check.js`, which
  records the canvas's calls, would need a stand-in for a WebGL context to test the new path's calls). A render check
  in a headless Edge, beside `waterfall_render_check.py` and with its rows, draws the same slices both ways and
  compares the pictures within a tolerance (`readPixels` against `getImageData`), loses and restores the context
  (`WEBGL_lose_context`), and refuses WebGL to see the 2D path take over. It can run on this computer's graphics
  processor: a headless Edge with the graphics processor allowed reported its compositing, its 2D canvas and its
  rasterisation hardware accelerated on the Intel Iris Xe Graphics (Section 153.1). Without one it needs SwiftShader
  allowed for the test (`--use-angle=swiftshader --enable-unsafe-swiftshader`, and the performance caveat waived).

![Figure 467](figures/framework_wf_webgl_flow.png)

*Figure 467. The 3D waterfall drawn with WebGL2: the rows and the slices kept as now, each slice reduced to the plot's
pixel columns and uploaded once as a row of a ring texture; at every frame the vertex shader turns the levels into
heights and places them, and the graphics processor draws every slice as a fill and a line with a depth test into the
plot area's canvas; the axes in the margins' 2D tiles, the slices' times as page text; without WebGL2, or after a lost
context, the present 2D drawing. Drawing: `scripts_archive/waterfall_webgl/fig_webgl_flow.py`.*

### 156.3 What it costs

At every frame the graphics processor draws a fill and a line of $2M$ vertices each for each of the $n$ slices shown,
and each message uploads its $k$ new slices of $M$ levels of 4 bytes:

$$
V = 4\,M\,n, \qquad U = 4\,M\,k,
\tag{554}
$$

with $V$ the vertices of a frame and $U$ the bytes a message uploads. In the 3D window of the render check, $M = 613$
columns and the 143 slices kept there (Section 150.4): $V = 4 \times 613 \times 143 = 350\,636$ vertices a frame,
$1.05 \times 10^{7}$ a second at 30 frames. At the spectrogram's defaults, $k = 93.75/30 = 3.125$ slices a message
on average (Section 150.4): $U = 4 \times 613 \times 3.125 = 7\,663$ bytes a message, 230 kB a second. A window
maximised on a screen of 2560 by 1440 at 100 %, about 2400 columns with 200 slices, gives
$V = 4 \times 2400 \times 200 = 1\,920\,000$ vertices a frame, $5.8 \times 10^{7}$ a second. The fragments are about
one for each pixel of the plot area for the fills, the front slices hiding the rest, and the lines' pixels besides;
the 2D drawing passes over its picture five times for each slice (Section 150.1). The main thread keeps the reduction
to columns, microseconds a slice, and the calls; the 295 ms of each second that case F leaves for a maximised window
at the defaults (Section 150.6, Table 355) are pixel work, which moves to the graphics processor. Neither the
graphics processor's time nor the processor's with this framework has been measured.

### 156.4 Remote operation and the Raspberry Pi

- **A Pi running the program, its pages in a browser elsewhere.** The drawing happens where the page is shown. The Pi
  sends the rows as now, 4100 bytes a row at the default 1025 bins, 384 kB a second at 93.75 rows a second, and the
  remote computer's graphics processor draws them; nothing changes on the Pi. On a laptop whose browser draws on its
  graphics processor the 3D window's drawing leaves the page's main thread, where Section 150 found it.
- **A Pi with its own display.** WebGL2 rests on OpenGL ES 3.0. The Pi 4's V3D driver has been a conformant
  OpenGL ES 3.1 implementation since January 2020 (Igalia, <https://blogs.igalia.com/itoral/2020/01>; certified by
  the Khronos Group), and the Pi 5's VideoCore VII has conformant OpenGL ES 3.1 and Vulkan 1.2 drivers (Igalia,
  <https://www.igalia.com/2023/09/28/Raspberry-Pi-5-Announced.html>). Whether the Pi's Chromium draws WebGL2 on the
  graphics processor is to be read on the device, on its page `chrome://gpu` ("WebGL2: Hardware accelerated"); one
  user's report shows it on a Pi 5 under another operating system (FydeOS, <https://community.fydeos.io/t/topic/40762>).
  Where it does not, `failIfMajorPerformanceCaveat` leaves the 2D drawing. How many of Eq. (554)'s vertices a Pi's
  graphics processor draws in a frame was not measured; fewer columns (one for every two device pixels) or fewer
  slices would cut $V$ in proportion, a parameter for case D1's Look panel if a Pi needs it.

### 156.5 The cases for the user

*Table 374. The steps of the WebGL2 framework, as cases for the user; each keeps the 2D drawing as the fallback.*

| Case | What it covers | The work | What it needs |
|---|---|---|---|
| Prototype first | A page of its own drawing the render check's slices at the defaults both ways, measured as Section 153.1 measured the tiles (the processor's time of all of Edge) with the compositing on the processor and on this computer's graphics processor, with the rows and setup of `wf_shift_bench.py` (Section 150.6) so that the 2D numbers compare, and on a Pi with a display if one is at hand | A page and a benchmark script, in `scripts_archive` | Nothing in the program |
| D1 | The 3D window (`waterfall.js`) in WebGL2, today's oblique view and looks, a choice in its Look panel, Drawing: Automatic or 2D | The renderer in `wf3d.js`; the Plot option for a WebGL plot area in the tiles; the times as page text; the render check of Section 156.2 | A graphics processor in the browser that shows it, else 2D as now |
| D2 | D1, and the zoom window's 3D view and the FRA page's decay views | Their calls to the renderer | As D1 |
| D3 | D2, and views the 2D drawing cannot give: a perspective, turning the stack by dragging, the newest slice at either end | A camera matrix and the pointer's dragging; the 2D fallback keeps the oblique view | As D1 |
| D4 | The main page's spectrogram (2D) in WebGL2, as maia-sdr draws its waterfall: the ring texture and one rectangle, scrolled by a uniform (Section 156.6, Table 375) | Its own renderer beside `app.js`'s; its render check | As D1; independent of D1 to D3; it saves drawing, not bytes on the link |

The prototype answers what Eq. (554) leaves open, the graphics processor's and the processor's time on this computer,
before any of the program changes. D1 to D3 build on one another; D4 stands alone and would take the spectrogram's
colouring and its copy into the plot area off the main page's thread, where they run beside everything else the main
page draws. Section 156.6 finds what that saves, and that it leaves the bytes on the link as they are.

### 156.6 The spectrogram drawn as maia-sdr draws its waterfall would save drawing, not bytes on the link

The user asked how maia-sdr's 2D WebGL waterfall would perform with this program's spectrogram, on the view that
drawing in the browser keeps down the data that cross the link. Two questions are mixed in it: what crosses the link,
which the server decides and not the page's way of drawing, and what the drawing costs the page. This subsection takes
them in turn (Eq. 555, Figure 468; Table 375) and then sets out the cases for the link.

**Both programs already send levels and draw them in the browser.** The spectrogram's rows are not made in the engine:
the engine hands the gateway the input's samples, the gateway transforms one channel into rows (`main_page.cpp` calls
`spectrogram_feed` of `gateway/src/processing.cpp`) and sends each row as a 32-bit float level in dBFS for every bin,
and the page colours and draws them (`app.js`, `sgAddRows`, `sgPaintRow`, `drawSpectrogram`). maia-sdr sends lines of
4096 32-bit floats of linear power with no header (`maia-httpd/src/spectrometer.rs`, `buffer_u64fp_to_f32`;
`maia-wasm/src/websocket.rs`), which its page turns into logarithms and draws. What keeps maia-sdr's link small is that
its FPGA averages (or holds the peak of) many 4096-point transforms into each line, so that the lines come at a rate
the user sets, 20 a second by default (`maia-wasm/src/ui/preferences.rs`,
`spectrometer_output_sampling_frequency: 20.0`; the number of transforms averaged follows from it in
`maia-httpd/src/httpd/spectrometer.rs`). The gateway does the same above a fixed rate: when the transforms come faster
than 100 a second, it averages the power of consecutive ones into one row (`processing.h`, `kSgramMaxRowsPerS = 100`;
`processing.cpp`, `sgram_setup` and `sgram_segment_done`; the state reports the number as `rows_averaged`). The bytes
that the rows take on the link are then

$$
B = \bigl(4\,(N/2 + 1) + 1\bigr)\,R + 57\,m, \qquad R = \frac{S}{\lceil S/100 \rceil}, \qquad
S = \frac{f_\mathrm{s}}{N\,(1 - o)},
\tag{555}
$$

with $B$ the bytes a second, $N$ the transform's length and $N/2 + 1$ the bins of a row, $R$ the rows a second, $S$ the
transforms a second for the input's sample rate $f_\mathrm{s}$ and the overlap $o$, $\lceil S/100 \rceil$ the
transforms averaged into a row, and $m = \min(30, R)$ the messages a second (the gateway's 30 passes, a message only
when rows were made); each level takes 4 bytes and each row one flag byte, and each message 56 bytes of header and on
average about one of padding (`sgAddRows`). At the defaults, $f_\mathrm{s} = 48$ kHz, $N = 2048$ and $o = 0.75$:
$S = 48\,000 / (2048 \times 0.25) = 93.75$, nothing averaged, $R = 93.75$, and

$$
B = 4101 \times 93.75 + 57 \times 30 = 384\,469 + 1\,710 = 386\,179\ \mathrm{B/s},
$$

the 386 kB/s measured (performance_review.md, the main page's own traffic at the default settings), 3.1 Mbit/s and about
40 % of the 973 kB/s that the main page received in that run. maia-sdr's default is $4096 \times 4 \times 20 = 327\,680$
B/s, 328 kB/s, about the same. Where no transforms are averaged, $R = S$ and
$B \approx 4\,(N/2)\,f_\mathrm{s} / (N\,(1-o)) = 2 f_\mathrm{s} / (1-o)$, the same for every $N$, since a longer
transform has proportionally more bins and fewer rows; where the limit acts, $R$ lies between 50 and 100 rows a second
and $B$ grows with $N$. Figure 468 shows both: at 48 kHz the bytes stop growing at $N = 2048$ for 75 % overlap, at about
385 kB/s, and at $N = 4096$ for 87.5 %, at about 770 kB/s; at 192 kHz and 75 % they reach 1.54 MB/s, 12.3 Mbit/s, from
$N = 8192$ on. On a slow link these rows do not fit whatever draws them: the review's reader at 2 and 0.5 Mbit/s lost
1009 and 1415 spectrogram messages in a minute, the spectrogram alone needing 3.1 Mbit/s (performance_review.md, "The
age limit and the socket's cap"). A drawing in WebGL changes none of these bytes.

![Figure 468](figures/framework_sgram_link_bytes.png)

*Figure 468. The bytes a second that the main page's spectrogram rows take on the link, by Eq. (555), against the
transform length: at 48 kHz for the four overlaps of the spectrogram's settings and at 192 kHz for the default
overlap, with the 386 kB/s measured at the defaults, maia-sdr's 328 kB/s at its default 20 lines of 4096 points a
second, and the link rates of the review's slow-link test, 2 and 0.5 Mbit/s. Left of each corner the gateway averages
transforms into at most 100 rows a second and the lines coincide; right of it the bytes are
$2 f_\mathrm{s} / (1 - o)$ for every length. Levels of 16 bits (case T1) would halve each line. Drawing:
`scripts_archive/waterfall_webgl/fig_sgram_bytes.py`.*

**What the drawing costs now, measured.** For each row the page reduces the row's bins to the plot's pixel columns,
the largest bin in each column (`sgColumns`), looks each column's colour up in the colour map's table, and writes the
row into a picture of $F$ columns by `cap` rows with `putImageData` (`sgPaintRow`); $F$ is the plot area's width in
device pixels and `cap` the rows that the history holds, $\lceil 10\ \mathrm{s} / 10.67\ \mathrm{ms} \rceil = 938$ at
the defaults (`sgReset`). At each draw, about 30 a second, the page copies the whole picture into the plot area
(`drawSpectrogram`): one to one across, since the picture is as wide as the plot area, and scaled from 938 rows to the
plot area's height and flipped, with image smoothing off, in two parts once the ring has wrapped. A change of Top or
Bottom of the colour scale, of the colour map, of the units or of the calibration offset colours every kept row again
(`sgPrepare`); a change of the frequency axis or of the plot's size reduces them all again as well. On the mini PC the
rows came to 3.7 ms of each second (performance_review.md, "Where a page's time went"),
$3.7\ \mathrm{ms} / 93.75 = 39\ \mu\mathrm{s}$ a row.

`scripts_archive/waterfall_webgl/sgram_draw_bench.py` measured the rest on this computer. It runs the main page's own
code in a headless Edge, the page served without an engine or a gateway as the render checks serve it, and hands it
made-up messages in the gateway's format through the page's own handling of them (`sgAddRows`, `forwardWaterfall`,
`requestDraw`), at the spectrogram's defaults, in three windows: 1400 by 900 CSS pixels at pixel ratios of 1 and 2,
whose plot area is 914 by 194 CSS pixels (0.18 and 0.71 million device pixels), and 2560 by 1350 at 1, with a plot
area of 2074 by 344 (0.71 million). Each was run with the drawing and the compositing on the processor
(`--disable-gpu`) and with the graphics processor, the Intel Iris Xe, allowed, Edge then reporting its 2D canvas
drawn by the graphics processor. Table 375 gathers the results; in the three windows, in that order:

- **A row** took 38, 31 and 36 µs on the processor, as the mini PC's 39 µs. With the graphics processor it took 39 µs
  where the picture was 914 columns wide and 101 and 104 µs where it was 1828 and 2074, the row going into a canvas
  that the graphics processor keeps.
- **The repaint** of the 938 rows took 36, 40 and 44 ms on the processor (medians of seven; single repaints 28 to
  88 ms), and 30, 110 and 89 ms with the graphics processor: one long frame for each change of the colour scale.
- **A draw** took 2.0, 5.3 and 4.5 ms on the processor, each followed by a read-back of one pixel so that the drawing
  is done inside the time (Table 357's method). The copy alone, `drawSpectrogram`'s own lines for it, took 0.5, 2.7
  and 2.5 ms, 2.8 to 3.8 ms for each million plot pixels, against 1.3 to 1.7 ms for a copy of the same size without
  scaling: at 30 draws a second, 15 to 81 ms of each second for the copy and 60 to 160 ms for the whole draw. The
  estimate taken from the 3D window's copy, 3.6 to 6.4 ms for each million pixels, was high: this copy is 1.7 to 2.8
  times a copy without scaling, where the 3D window's was nine. With the graphics processor the script's own share
  of a draw was 0.7 to 0.8 ms and of the copy at most 0.1 ms, the timer's resolution here; there the read-back was
  left out, since it would time the read-back and can move a canvas to the processor.
- **The whole stream,** 30 messages and 93.75 rows a second, took Edge's processes 27, 46 and 27 % of a core on the
  processor (the renderers 21 to 31 %) and 32, 30 and 39 % with the graphics processor (the renderers 15 to 20 %, the
  GPU process 15 to 18 %), against 1 to 7 % with the page idle. Single rounds of 10 s lay between 18 and 48 % on the
  processor and between 23 and 42 % with the graphics processor, so that at a pixel ratio of 1 the two ways do not
  differ beyond the spread. Drawing on the graphics processor moved part of the work into the GPU process and saved
  processor time clearly only at a pixel ratio of 2 (46 to 48 % against 23 to 42 %), as for Section 153's streaming
  plot, where Edge's processes went from 88.6 to 75.3 % of a core (Table 360).

**What maia-sdr's method would change (case D4).** This is the path that the program's survey proposed before the
program was built (`notes/Soundcard_measurement_apps_survey.md`, Section 13.10): each new row written into one line of a
texture used as a ring with `texSubImage2D`, and the levels and the colour map applied in a shader, with the levels sent
as 8 bits scaled to the display range. The program as built sends 32-bit levels instead, which its readouts, the bin
slice, the 3D window and a change of the colour scale without new data need, and draws with a 2D canvas, as the survey
found OpenWebRX doing. In D4 the levels, not colours, would be kept in a ring texture of $F$ columns by `cap` rows
(R32F, or R16F at half the upload). Each row, reduced to the columns as now, would be uploaded with one `texSubImage2D`
of $4F$ bytes. Each frame would draw one rectangle whose fragment shader finds its row from the ring's newest row (a
uniform), reads the level, turns it into an index of the colour map by Top, Bottom, the offset and the linear rule as
`sgPaintRow` does, and looks the colour up in a texture of the colour map. Table 375 sets it beside the present drawing
and maia-sdr's. It would save the colouring of each row and its `putImageData`, which on this computer took 31 to 38 µs
a row on the processor and 101 to 104 µs into a wide canvas that the graphics processor keeps; the repaint at each
change of the colour scale or the colour map, 36 to 44 ms on the processor and up to 110 ms with the graphics processor
here, which becomes a few uniforms; and, on a browser that draws WebGL on a graphics processor but its 2D canvases on
the processor, the copy's 2.8 to 3.8 ms for each million plot pixels a draw (the rows Canvas and WebGL2 of
`chrome://gpu` tell which a browser does). It would not save the bytes on the link, nor the reduction of each row's bins
to columns; how much of the GPU process's 15 to 18 % of a core it would leave was not measured, which is the prototype's
question (Table 374). Without WebGL2 on a graphics processor, `failIfMajorPerformanceCaveat` keeps the present drawing,
as for D1: on this computer Edge with the graphics processor turned off gave no WebGL2 context when asked with it, and
one drawn by Microsoft's software renderer (the Basic Render Driver) when asked without it. WebGL2 promises textures of
only 2048 by 2048 (the least `MAX_TEXTURE_SIZE` that OpenGL ES 3.0 allows: the OpenGL ES 3.0.6 specification, Khronos
Group, 1 November 2019, Table 6.28, p. 273, <https://registry.khronos.org/OpenGL/specs/es/3.0/es_spec_3.0.pdf>; Edge
reported 16384 on this computer's Iris Xe), while `cap` reaches 4096 rows (`SGRAM_MAX_ROWS`) and $F$ passes 2048 on a
wide or dense screen; D4 reads the limit and keeps the present drawing above it, or splits the ring into two textures.

It would also draw the rows better. The present copy, with image smoothing off, scales 938 rows into a plot area of
fewer device pixel rows by taking the nearest row for each pixel row: for a plot area $h$ device pixels high it draws
one of every $938/h$ rows and passes over the others, and which ones it draws changes as the ring moves, so that a
short event can show in one frame and not in the next (`imageSmoothingEnabled = false` and the scale $h/938$ in
`drawSpectrogram`). The benchmark saw it: with the history at a floor of −150 dBFS and one row at 0 dBFS, the top of
the colour scale, moved on one row a draw, the row's colour showed in the plot area's middle column in 3 of 18, 3 of
11 and 3 of 12 draws for plot areas 194, 388 and 344 device pixels high, once every 4 to 5, every 2 and every 2 to 3
draws, as $938/h$ = 4.8, 2.4 and 2.7 says, on the processor and with the graphics processor alike. At the defaults the
rows move 3.1 a draw, so that a one-row event shows in about $h/938$ of the draws while it crosses the picture, 0.21
to 0.41 of them here. The fragment shader can take the largest level of
the rows that fall into its pixel row, about $938/h$ reads, as `sgColumns` takes the largest bin of each column. What
D4 would not take from maia-sdr is its filtering across the bins: maia-sdr filters its texture linearly without
mipmaps ("We do not use mipmaps for the waterfall texture", `Textures::new` in `waterfall.rs`), so that where its 4096
bins fall on fewer pixel columns each pixel mixes the two bins nearest its centre and passes over the others, and a
narrow line between them can be lost; D4 keeps the largest bin of each column.

*Table 375. The main page's spectrogram drawn now, by maia-sdr's waterfall, and as case D4 would draw it: what crosses
the link and what each part of the drawing costs, at the spectrogram's defaults (48 kHz, 2048 points, 75 % overlap,
10 s of history: 93.75 rows a second, 938 kept); $F$ the plot area's width and $h$ its height in device pixels. The
present drawing's times on this computer by `sgram_draw_bench.py`, a headless Edge, in windows of 1400 by 900 CSS
pixels at pixel ratios of 1 and 2 and of 2560 by 1350 at 1 (medians; one run of three rounds); the mini PC's from
performance_review.md.*

| Part | Now, 2D canvases drawn on the processor | Now, 2D canvases drawn by a graphics processor | maia-sdr | Case D4 |
|---|---|---|---|---|
| Bytes on the link | 386 kB/s, Eq. (555) | The same | 328 kB/s, 20 lines of 4096 floats a second | The same as now |
| What sets the rate of rows or lines | The transforms, averaged above 100 a second | The same | The spectrum rate that the user sets, the FPGA averaging | The same as now; cases T1 and T2 below |
| Each row on the page | The largest bin of each column, a colour from the table, `putImageData`: 31 to 38 µs on this computer, 39 µs on the mini PC | The same, the row going into the canvas the graphics processor keeps: 39 µs at 914 columns, 101 to 104 µs at 1828 and 2074 | The logarithm of 4096 values; the new lines uploaded at the next frame | The largest bin of each column, one `texSubImage2D` of $4F$ bytes; no colouring; not measured |
| Each draw, about 30 a second | 2.0 to 5.3 ms, of which the picture's copy, scaled from 938 rows to $h$, 0.5 to 2.7 ms: 2.8 to 3.8 ms for each million plot pixels | 0.7 to 0.8 ms of script, the copy at most 0.1 ms; the pixels in the GPU process | One rectangle; the level's colour found in the fragment shader | As maia-sdr |
| The stream at the defaults, Edge's processes (% of a core) | 27 to 46, the renderers 21 to 31 | 30 to 39, the renderers 15 to 20, the GPU process 15 to 18 | — | Not measured |
| A change of Top, Bottom, colour map, units or calibration | Every kept row coloured again: 36 to 44 ms | The same: 30 to 110 ms | Uniforms, or a new colour-map texture | Uniforms, or a new colour-map texture |
| A change of the frequency axis or the plot's size | Every kept row reduced and coloured again | The same | — | Every kept row reduced and uploaded again |
| The kept rows into the plot's pixel rows | The nearest row for each pixel row: a one-row event shows in about $h/938$ of the draws (measured 3 of 11 to 3 of 18 draws, moving one row a draw) | The same, measured alike | Linear filtering of its 512 lines | The largest level of each pixel row's rows |
| The bins into the plot's pixel columns | The largest bin of each column | The same | Linear filtering of 4096 bins without mipmaps: the two nearest each pixel | The largest bin of each column, as now |
| What it needs | Any browser | A browser whose row Canvas reads "Hardware accelerated" | WebGL2 | WebGL2 on a graphics processor and textures of $F$ by `cap` (16384 on this computer); otherwise the present drawing |

**The cases for the link.** What crosses the link is the gateway's to decide, so the ways to fewer bytes are its own,
and each stands apart from D4:

- **T0, as now.** The settings already trade bytes for time steps: where no transforms are averaged, 50 % overlap
  halves Eq. (555) and no overlap quarters it (Figure 468), at the cost of rows twice or four times as far apart and,
  without overlap, of the signal near the windows' edges weighing little.
- **T1, levels of 16 bits.** The gateway sends each level as a signed 16-bit integer in steps of 1/64 dB, which spans
  ±512 dB, holds the −300 dBFS that the gateway writes for no power (`processing.cpp`, the logarithm of at least
  $0.5 \times 10^{-30} / 0.5$), and rounds each level by at most 1/128 dB; the page turns the levels back into 32-bit
  floats on arrival, so that nothing after `sgAddRows` changes. It halves Eq. (555): $2051 \times 93.75 + 1\,710 = 194$
  kB/s at the defaults. It needs a new form of the spectrogram's message or a flag in it (interfaces.md), the gateway's
  writer, the page's `sgAddRows` and the message it forwards to the 3D window (`forwardWaterfall`), and the checks.
- **T2, a lower limit of rows, as maia-sdr's spectrum rate.** The limit of 100 rows a second becomes a setting (for
  example 100, 50, 25 or 10), the gateway averaging more transforms into each row. At the defaults with 25,
  $\lceil 93.75/25 \rceil = 4$ transforms go into each row, $R = 23.4$, and
  $B = 4101 \times 23.4 + 57 \times 23.4 = 97$ kB/s, a quarter; the rows are 42.7 ms apart instead of 10.7 ms, which
  the bin slice, the 3D window's slices and the cursor's readings show, while the 2D picture, which already draws one
  of every $938/h$ rows, shows averaged rows instead of picked ones. The averaging is of power, as now; a peak hold, as
  maia-sdr's other mode, would keep short events. It needs the setting among the spectrogram's settings and in its
  message to the gateway, `sgram_setup`'s averaging from it, and the checks; the page's history follows from the row
  interval as now (`sgReset`).
- **T1 and T2 together** at the defaults with 25 rows a second: $2051 \times 23.4 + 57 \times 23.4 = 49$ kB/s, below
  the 62.5 kB/s of the slow-link test's 0.5 Mbit/s.
- **Not proposed.** Rows reduced to the page's columns in the gateway would send fewer bytes only where the bins
  outnumber the columns, at long transforms, and would lose the bins that the readouts, the bin slice and the 3D window
  use; performance_review.md set the same aside for the spectra ("What was not done, and why"). Levels sent as 8-bit
  colour indexes would take a quarter of the bytes, but the levels would be gone and a change of the colour scale
  would apply only to new rows.

Whether D4 is worth building rests on what the user's browsers do and on what the prototype of Table 374 finds for
D4's own costs. Drawing on the processor, the copy is the larger part of each draw, and D4 removes it where WebGL has a
graphics processor; with a graphics processor for both, D4 removes the rows' uploads into a wide canvas (about 100 µs
each here) and the long repaints, and what it leaves in the GPU process is open; without a graphics processor it does
nothing. For remote operation over a slow link, only T1 and T2 change anything. The cases for the user are D4
(Table 374), T1 and T2, alone or together; T2 is taken up in Section 156.7.

### 156.7 The limit of 100 rows a second as a setting changes time steps for bytes, and leaves three choices

The user asked to consider exposing the gateway's limit of 100 rows a second (`kSgramMaxRowsPerS`, `processing.h`) as
a user option, case T2 of Section 156.6. The limit $L$ sets how many transforms the gateway averages into one row,
$k = \lceil S/L \rceil$ for $S$ transforms a second, so that the rows come at $R = S/k$, between $L/2$ and $L$ a second
whenever $S > L$, and at $S$ otherwise; Eq. (555) holds with 100 replaced by $L$. At the defaults $S = 93.75$, so that
today's limit averages nothing; it acts on short transforms and high sample rates (at 48 kHz and 75 % overlap below
$N = 2048$, at 192 kHz below $N = 8192$; Figure 468).

**A lower limit** sends fewer bytes, in proportion to $R$ (Section 156.6: 97 kB/s instead of 386 at 25 rows a
second), gives the page fewer rows to paint (39 µs each on the mini PC) and the 3D window fewer slices, whose drawing
grows with the slices a second (Section 150). It costs time steps: the rows are $1/R$ apart in the picture, the bin
slice, the 3D window and the cursor's readings. With the power averaged as now, each row is the mean of $k$ transforms:
the floor's scatter falls as $1/\sqrt{k}$, and an event that fills one transform of the $k$ reads
$10 \log_{10} k$ dB lower (6.0 dB at $k = 4$, 10 dB at $k = 10$). A peak hold, the largest power of each bin over
the $k$ transforms (maia-sdr's other mode), keeps such an event's level and raises the floor's reading instead.

**A higher limit, or none,** changes nothing at the defaults. Where it acts, the bytes rise at most to the
$2 f_\mathrm{s}/(1-o)$ that long transforms send already (Eq. 555 with nothing averaged), but the rows a second rise to
$S$: 187.5 at 48 kHz with 1024 points, 375 at 192 kHz with 2048. The page's work rises with them (39 µs a row on the
mini PC, 15 ms of each second at 375 rows); the history keeps at most 4096 rows (`SGRAM_MAX_ROWS`, `app.js`), so that
10 s of history needs $R \le 409$; the gateway keeps at most 2000 rows waiting for a page (`kSgramPendingMax`), 5.3 s
at 375 rows a second; and the 3D window draws a slice for every row unless its One slice every says otherwise, four
times Section 150's slices at 375 rows a second.

What stays as it is: the limit belongs with the spectrogram's settings in the gateway's state, beside the transform's
length, the window and the overlap, so that a preset saves it with them (`preset.cpp`, `load_spectrogram`; the preset
file's `spectrogram` section, preset_file_format.md, Section 7.3), and the state's `rows_averaged` reports $k$ as now.
The default stays 100 and the power mean, so that nothing changes until the user chooses. The choices left to the
user:

- **The values offered.** (a) 100 and lower: 100, 50, 25, 10 and 5 rows a second. (b) These and higher: 200 and 400
  as well, with the costs above. (c) A number field instead of a list, from 1 to a maximum the user names.
- **How the transforms are combined.** (a) The power mean, as now. (b) A choice between the power mean and a peak
  hold.
- **Where the setting sits.** (a) Among the spectrogram's settings on the main page, beside Overlap and History. (b) In
  the spectrogram's FFT dialog ("Spectrogram: FFT length and window", `app.js`, `FFT_TARGETS.spectrogram`), beside
  the length that, with the overlap, sets how fast the transforms come, so that the main panel stays as it is.

**The user's choices.** The values (a), 100 and lower; the combining (b), a choice between the power mean and a peak
hold; the place (b), the spectrogram's FFT dialog. The limit is therefore a list of 100, 50, 25, 10 and 5 rows a
second at most, with a second list for the power mean or the peak hold, both in the FFT dialog and both kept with the
spectrogram's settings in the gateway's state and in presets; the defaults are 100 and the power mean, as now.
