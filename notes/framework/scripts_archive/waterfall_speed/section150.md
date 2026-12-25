## 150. The 3D waterfall's drawing passes over its whole picture five times a slice: the costs and the ways to cut them

The user found the 3D waterfall window's drawing too slow and asked for a careful look at its code in the pages, with
the ways to make it faster open, WebAssembly and WebGL among them. This section reads the drawing path from the main
page's rows to the composited window (`frontend/web/app.js`, `waterfall.js`, `wf3d.js`, `plot.js`, `display.js`), turns
the measurements of Table 181 into a model of the window's cost at any picture size and row rate (Eq. 536, Table 354,
Figure 439), shows that the window's drawing runs on the main page's own thread (Section 150.2), notes what the zoom
window's 3D view shares with it (Section 150.3), and gives the ways to cut the cost as cases, with what each saves and
what it costs (Section 150.4, Table 355, Eq. 537). At the user's request case F, the small fixes, was built; Section
150.6 gives it as built, with a benchmark of the drawing's parts at two picture sizes (Table 356) on which the model of
Section 150.1 and the costs of Table 355 also rest. All the measurements are those of a headless Edge without a graphics
processor; a browser that draws its canvases on a graphics processor was not measured, and which of the two the user's
browser does decides which case gains most (Section 150.5).

### 150.1 Each new slice and the frame after it pass over a picture-sized canvas five times

A row travels from the gateway to the window's screen in five steps, read from the code:

1. The main page hands every spectrogram message it receives to the window while the window is open:
   `forwardWaterfall` copies the message's rows and flags into new arrays and posts them with the context
   (`wfContext`: the level offset, the unit, the frequency limits, the hold), the arrays' buffers transferred rather
   than copied again.
2. The window's `takeRows` copies each row it keeps (`data.slice`) and calls `addSlice` for every `every`-th row (One
   slice every); after each message it asks for a frame, whether or not the message added a slice.
3. `addSlice` reduces the row to one level per pixel column of the front slice (`Wf3d.heights`, with the columns of
   `Wf3d.columns`, kept until the axis or the width changes) and shifts the picture: the spare canvas is cleared over
   its whole size (`clearRect`), the picture is copied into it one step down and to the left (`drawImage`), and the two
   are swapped. The new slice is then drawn at the back, behind what is there (`destination-over`): its curve stroked
   and its area filled, each a path through its $M$ columns (`Wf3d.drawSlice`).
4. At the next animation frame (`ScmDisplay.scheduler`, at most the Display rate a second) `draw()` starts the plot
   afresh: `Plot.begin` fills the whole canvas with the backdrop, the canvas being opaque, and the plot area with the
   plot's colour; the picture is copied onto the plot (`drawImage`); the floor, the axes' labels and the frame are
   drawn, and the side panel's lines are written where their text changed.
5. The browser hands the changed canvas to its compositor (its commit) and composites the window again.

A new slice and its frame therefore pass over a picture-sized area five times: the clear and the copy of the shift,
and the backdrop, the plot's fill and the picture's copy of the frame, the backdrop covering the whole canvas, more
than the picture (Figure 438). The slice's line and fill add work that grows with the slice's area, drawn behind what
is there at 2.3 to 2.5 times the cost of the same slice in a repaint (Table 356); the floor and the labels add a fixed
amount. The commit and the compositing come on top: in the main page's own trace, with the canvases drawn and
composited on the processor, they were 75 ms a second of `Commit` on the main thread and 140 ms a second of
`SoftwareRenderer::DoDrawQuad` on the compositor's thread (performance_review.md, "Where a page's time went").

![Figure 438](figures/framework_wf_passes_flow.png)

*Figure 438. What one new slice of the 3D waterfall window and the frame after it do, from the row posted by the main
page to the composited window; the dashed blocks pass over the whole picture: the shift's clear and copy, the frame's
fills of the canvas and the plot area (one block), and the picture's copy onto the plot. Limited: about five passes
over a picture-sized canvas for each slice and frame, which grow with the picture's pixels. Drawing:
`scripts_archive/waterfall_speed/fig_wf_passes_flow.py`.*

Table 181 gives what these steps cost in a headless Edge without a graphics processor, for the render check's picture
of $A_0 = 908 \times 747 = 678\,276$ device pixels: a slice added by the shift, $t_\mathrm{slice}$, and a frame,
$t_\mathrm{frame}$, each in four runs. Every part of them grows with the picture's pixels: in this section's own
benchmark at two sizes (Section 150.6, Table 356), from 777 600 to 2 665 000 pixels, 3.43 times as many, a new slice's
drawing behind the picture took 3.44 times as long, the shift 4.25 times and a frame 3.88 times, while the slices'
columns grew only 2.51 times; the fill under a slice covers more pixels as the slice grows in height as well as in
width. Per pixel of the picture each run therefore gives a slice's cost $a_s = t_\mathrm{slice}/A_0$ and a frame's
$a_f = t_\mathrm{frame}/A_0$. For the first run $a_s = 2.11\ \mathrm{ms}/678\,276 = 3.11$ ns and
$a_f = 1.38\ \mathrm{ms}/678\,276 = 2.03$ ns; over the four runs $a_s$ lies from 1.43 to 3.36 ns and $a_f$ from 1.98
to 2.32 ns (`scripts_archive/waterfall_speed/wf_cost_model.py`). With $r$ new slices and $f$ frames a second, the
window's drawing as it was before case F (Section 150.6) took

$$C = (r\,a_s + f\,a_f)\,A \tag{536}$$

of each second on the renderer's main thread, with $A$ the picture's device pixels; with $a_s$ and $a_f$ in ms per
pixel, $C$ is in ms of each second. Eq. (536) gives Section 80.7's numbers again at the render check's picture with a
frame for each of its 23.4 slices a second, as it is built from them:
$23.4 \times (2.11 + 1.38) = 81.7$ ms of each second for the first run, 54.1 to 90.1 ms for the four.

The render check's rate is not the program's default. The spectrogram's defaults are 2048 points with Hann and 75 %
overlap (interfaces.md, Section 8.7), a new row every $2048 \times (1 - 0.75) = 512$ frames, 10.7 ms at 48 kHz, so
$r = 48\,000/512 = 93.75$ rows a second; at 96 and 192 kHz the segments would come faster than 100 a second, and 2 or
4 of them are averaged into each row (interfaces.md, Section 8), 93.75 rows a second again. The gateway sends the rows
at its update rate, 30 messages a second by default, all rows made since the last message in one (interfaces.md,
Section 8), and the window draws a frame for each message, so that at the defaults $r = 93.75$ and $f = 30$: before
case F, about three shifts of the whole picture for each frame shown. With One slice every $k$ rows, $r$ falls by $k$,
but before case F $f$ did not, since the window drew a frame for every message (step 2).

The picture grows with the window and with the screen's scaling. Table 354 takes three examples: the render check's
window of 1400 by 900 CSS pixels as it is drawn now, a picture of 972 by 800 device pixels (the plot area of 908 by 770
and, since Section 142.4, the left and lower margins of 64 and 30 pixels under which the picture reaches, cropped by the
plot box since Section 142.5); a window maximised on a screen of 2560 by 1440 pixels at a scaling of 100 %, its viewport
taken as 2560 by 1350 CSS pixels, a picture of $2132 \times 1250 = 2\,665\,000$ device pixels, as the benchmark of
Section 150.6 drew it; and the same window on a screen of 3840 by 2160 pixels at 150 %, 1.5 times as many device pixels
each way, $3198 \times 1875 = 5\,996\,250$.

*Table 354. The 3D waterfall window's drawing time on the renderer's main thread before case F, by Eq. (536) with the
coefficients of Table 181's four runs (a headless Edge drawing on the processor), in ms of each second, for three
pictures and two rates, each a range over the runs: the slices' term $r\,a_s A$, the frames' term $f\,a_f A$ and
their sum $C$; above 1000 the window needs more than the whole thread. From
`scripts_archive/waterfall_speed/wf_cost_model.py`.*

| Picture | Device pixels, $A$ | Slices $r$ and frames $f$ a second | Slices' term | Frames' term | $C$ |
|---|---|---|---|---|---|
| The render check's window, 972 by 800 | 777 600 | 23.4 and 23.4 (Table 181's rows) | 26 to 61 | 36 to 42 | 62 to 103 |
| The render check's window, 972 by 800 | 777 600 | 93.75 and 30 (the defaults at 48 kHz) | 104 to 245 | 46 to 54 | 150 to 299 |
| Maximised on 2560 by 1440 at 100 %, 2132 by 1250 | 2 665 000 | 23.4 and 23.4 | 89 to 210 | 123 to 144 | 212 to 354 |
| Maximised on 2560 by 1440 at 100 %, 2132 by 1250 | 2 665 000 | 93.75 and 30 | 357 to 840 | 158 to 185 | 515 to 1025 |
| Maximised on 3840 by 2160 at 150 %, 3198 by 1875 | 5 996 250 | 23.4 and 23.4 | 201 to 472 | 277 to 325 | 478 to 796 |
| Maximised on 3840 by 2160 at 150 %, 3198 by 1875 | 5 996 250 | 93.75 and 30 | 804 to 1890 | 355 to 416 | 1159 to 2306 |

At the defaults the slices dominate: in the middle example their term is 357 to 840 ms of each second against 158 to
185 for the frames. A window maximised on a screen of 2560 by 1440 then needed 515 to 1025 ms of each second for its
drawing alone, from about half of the thread to all of it, and on a screen of 3840 by 2160 at 150 % 1159 to 2306 ms,
more than the whole thread in every run: the frames then fall behind and, as Section 150.2 shows, the main page's with
them. The benchmark of Section 150.6, on a quieter computer than Table 181's runs had, found 450 ms of each second for
the middle example at the defaults, a little below the range (Figure 439). These are the costs of drawing on the
processor. In a browser that draws its canvases on a graphics processor the clears, the copies and the fills run
there, from commands that the main thread records, and $a_s$ and $a_f$ on the main thread shrink to the recording's
cost; by how much was not measured.

![Figure 439](figures/framework_wf_cost.png)

*Figure 439. The 3D waterfall window's drawing time on the renderer's main thread against the picture's size: by
Eq. (536) with the coefficients of Table 181's four runs, a band from the fastest to the slowest run for Table 181's
23.4 slices a second with a frame for each and for the spectrogram's defaults at 48 kHz, 93.75 slices and 30 frames a
second; Table 181's four runs as points at its picture; at the defaults, from the parts that the benchmark of Section
150.6 measured at two pictures (Table 356), the code before case F, as built with it (Eq. 537 with $e = 1$) and with
case A besides ($e = 0$); one whole thread as a dotted line. Limited: before case F the drawing at the defaults took
0.15 to 0.30 of the thread at the check's window and all of it or more near 6 million pixels; F as built takes about a
third off; drawing on the processor, as measured. Drawing: `scripts_archive/waterfall_speed/fig_wf_cost.py`.*

### 150.2 The window's drawing runs on the same thread as the main page's

The main page opens the window with `window.open` and keeps the reference (`app.js`, the spectrogram's 3D button), and
the window answers it through `window.opener`; both pages come from the gateway's one origin. In the HTML Standard a
window opened so, without noopener, is created in its opener's browsing context group (section 7.3.2.1, "Creating
browsing contexts": the new auxiliary browsing context is appended to the opener's group), and the same-site windows
of one group share a single similar-origin window agent (section 8.1.2.2, "Integration with the JavaScript agent
cluster formalism"), an agent being the standard's idealised thread in which scripts run, with one event loop of its
own (section 8.1.2.1, "Integration with the JavaScript agent formalism"; the sections at
<https://html.spec.whatwg.org/multipage/document-sequences.html> and
<https://html.spec.whatwg.org/multipage/webappapis.html>).
Any browser therefore runs the main page's scripts and the window's on one thread, as it must for either to reach the
other's objects at once through `window.opener`. Chromium's own documents say the same of its processes: same-site
documents in one browsing context group live in one renderer process, whose main thread runs most of Blink
(`docs/process_model_and_site_isolation.md`, "Browsing Context Group" and "Principal Instance";
`docs/threading_and_tasks.md`, "Threads"). Drawing on the processor, the canvas work of Section 150.1 runs there too.

The window's $C$ is thus taken from the thread that the main page already uses, 17.3 % of it in the review's
measurement of the main page alone, in a headless Chrome drawing on the processor (performance_review.md, "How the
pages were measured on a slower processor"). When the two together need more than the thread, both pages lose frames,
and the main page's readouts and plots stutter with the waterfall's.

### 150.3 The zoom window's 3D view shares the drawing, at a far lower rate

The zoom window's 3D view draws with the same module (`Wf3d.stack` in `wf3d.js`, design B), one slice for each completed
record of the zoom, at most 100 a second and usually far fewer. Its `addRow` builds the list of every slice kept
(`slices3d`) at each new row, calling `rowLevels` for each, which builds a key from three page settings for every row
before it finds the row's levels kept; the shift needs only the new slice. Its spectrogram view rebuilds its whole image
at each new row and each change (`drawSg`), every pixel from its column's largest bin. Both cost little at one row per
record and are not what makes the 3D waterfall window slow, but a change to `wf3d.js` has to keep both windows working;
a new row's shift now takes the newest slice alone (Section 150.6). The main page's spectrogram writes one new row of
its ring image at a time (`sg.img` in `app.js`) and draws it with two copies, which grows with its plot, not with its
history.

### 150.4 The ways to cut the cost, as cases

Eq. (536) names what can be cut: the number of shifts, the pixels each pass covers, the number of passes on the main
thread, and the thread itself. When the slices that one message brings are added by one shift, the window's drawing
takes

$$C' = m\,(t_0 + \bar{k}\,t_1) + e\,f\,t_f \tag{537}$$

of each second, with $m$ messages a second and $\bar{k} = r/m$ slices in each ($m = 30$ and $\bar{k} = 93.75/30 = 3.125$
at the defaults), $t_0$ a message's own cost, its shift and the window's work, $t_1$ each slice's drawing behind the
picture and $t_f$ a frame, all in ms, and $e = 1$ while the frame is drawn on the main thread, $e = 0$ when it is not
(case A). Before case F every slice paid its own shift, as Eq. (536) has it. Section 150.6 measures $t_0$, $t_1$ and
$t_f$ for the middle example, and Table 355 gives each case's cost from those measurements. The cases:

**F. Small fixes inside the present design (built, Section 150.6).** (i) One shift for the slices of one message: the
picture is copied once by $k$ steps, $(-k\,\Delta x,\ k\,\Delta y)$, and the $k$ new slices are drawn behind it from
the front one to the back one. The shift copies whole pixels and Destination Over composites each new slice behind
everything there, so the picture is the one that $k$ single shifts give, except that a slice drawn at once at its place
keeps the edge pixels that a single shift would have cut at the picture's top or right edge; at the defaults it removes
about two of every three shifts. (ii) The shift in one pass: `drawImage` with the operation `copy` instead of a clear
and a copy. In the HTML Standard's drawing model the image is drawn onto an infinite transparent bitmap and composited
over the whole canvas within the clip (section 4.12.5.1.22, "Drawing model",
<https://html.spec.whatwg.org/multipage/canvas.html#drawing-model>), so `copy` also clears what the copy leaves
uncovered. (iii) A frame only when something shown changed: before case F a message that added no slice, with One
slice every above 1, still drew a frame. (iv) The allocation of each slice's heights.

**A. The picture as a layer of its own.** The picture becomes a canvas element of its own, placed over the plot area
in whole device pixels, with the backdrop, the plot's colour and the floor on a canvas beneath it and the labels, the
frame and the marks on one above it, both drawn only when they change. The frame's passes leave the main thread; the
browser's compositor blends the three layers instead, on its own thread, over the picture's area at each frame, two
layers more than today. The picture's transparent pixels show the plot's colour beneath, so it looks the same. The
checks that read the plot's pixels (`waterfall_render_check.py`) have to read the layers, and the layers have to sit
on whole device pixels at every scaling, or the browser resamples the picture.

**B. The drawing in a worker.** The picture's canvas is handed to a worker (`transferControlToOffscreen`; an
`OffscreenCanvas` with a 2D context in Chrome and Edge since version 69, Firefox 105 and Safari 16.4, by MDN's
browser compatibility data, <https://github.com/mdn/browser-compat-data>, `api/OffscreenCanvas.json` and
`api/HTMLCanvasElement.json`), the window passes the rows on to it, transferred, and the worker shifts and draws;
its frames reach the compositor without the main thread. The window's drawing then leaves the main page's thread
entirely, whatever it costs; the processor's total stays the same, so it combines with A and F. `wf3d.js` makes
canvases with `document.createElement` (`canvasOf`, `cssRgb`), which a worker has not: it would make
`OffscreenCanvas` there and take the colours resolved by the window. The page checks in Node need a stand-in for the
worker, and the zoom window, which shares `wf3d.js`, has to keep working with or without one.

**C. The window in a browsing context group of its own.** Opened with noopener, the window starts a new browsing
context group (HTML Standard, section 7.3.1.7, "Navigable target names", and section 7.3.2.3, "Groupings of browsing
contexts"), so its scripts may run on a thread of their own, and Chromium may then place it in another renderer
process; nothing the page can ask makes it do so. The window loses `window.opener` and the main page its reference:
the rows, the hello, the request for slices and the closing (interfaces.md, Section 35) move to a `BroadcastChannel`,
which copies the rows rather than transferring them (4100 bytes a row at the default 1025 bins), and the window can no
longer close with the main page by watching it. The processor's total stays the same.

**D. WebGL2: the graphics processor draws every slice at every frame** (design D of Section 80.3). The levels per column
are kept in a texture, one row of $4 M$ bytes uploaded for each slice of $M$ columns, and each frame draws every slice
that shows, a fill and a line each as triangle strips whose heights the vertex shader reads from the texture, about
$4 M (N + j_\mathrm{max})$ vertices: at the check's $M = 613$ and the 143 slices kept there (Section 142),
$4 \times 613 \times 143 = 350\,636$ vertices a frame. The main thread issues a few calls a frame; the passes over the
pixels are the graphics processor's. It opens any view, a true rotation and perspective, steps of a fraction of a pixel,
and no pile to keep. It needs a graphics processor: Chromium has deprecated its automatic fallback to WebGL drawn by
SwiftShader on the processor, WebGL creation is to fail instead, and its documents advise a 2D canvas as the fallback
(`docs/gpu/swiftshader.md`, "Automatic SwiftShader WebGL fallback is deprecated",
<https://chromium.googlesource.com/chromium/src/+/main/docs/gpu/swiftshader.md>). The 2D design therefore stays as the
fallback, two ways of drawing to keep alike; a lost context has to be rebuilt; lines wider than one pixel have to be
drawn as triangles; the headless checks, without a graphics processor, need `--enable-unsafe-swiftshader`; and the
render check's comparison of the shift with a repaint no longer covers what is drawn.

**E. WebAssembly.** The scripts' share of a slice is the reduction of its bins to columns, $O(L + M)$ operations for $L$
bins and $M$ columns, at the default 1025 bins microseconds; the rest is the browser's own drawing, in native code
already, and its compositing, which WebAssembly cannot reach. A rasterizer of its own in WebAssembly would still hand
each picture to the canvas with `putImageData`, a pass over the picture with its colours premultiplied, and the same
commit. Even at the longest FFTs the reduction stays small, since the spectrogram keeps a row's bytes times the rows a
second the same at any length (Table 118). Nothing measurable to gain.

**G. Fewer pixels.** The picture drawn at a fraction $q$ of the device resolution and scaled up in the frame, every term
in $A$ falling by $q^2$. Drawn in CSS pixels on the screen of 3840 by 2160 at 150 %, $q = 1/1.5$ and the picture is
$5\,996\,250/2.25 = 2\,665\,000$ pixels, the middle example's, which takes 295 ms of each second at the defaults with
case F (Section 150.6) instead of about 2.25 times as much. The lines are softer on a screen with a scaling above 100 %.
A software parameter: device pixels as now; CSS pixels; or a choice in the Look panel.

**H. Fewer slices.** One slice every $k$ rows exists already, 1 by default. At the defaults, $k = 4$ gives
$93.75/4 = 23.4$ slices a second, Table 181's rate, at most one in a message, and with F's frame only on a change
Eq. (537) gives the middle example $23.4 \times (t_0 + t_1 + t_f) = 23.4 \times (3.418 + 3.162) = 154$ ms of each
second, against 295 with a slice for every row (Section 150.6); the stack then spans four times the time. A software
parameter: 1 as now; a default chosen from the row interval so that slices come at most about 25 a second; or the
user's choice as now, with the cost said in the information.

*Table 355. The cases of Section 150.4 for the 3D waterfall window, with the main thread's drawing time for the window
maximised on a screen of 2560 by 1440 at 100 % at the spectrogram's defaults ($A = 2\,665\,000$, $r = 93.75$,
$m = f = 30$), by Eqs. (536) and (537) from the parts that the benchmark of Section 150.6 measured (Table 356), drawing
on the processor; one computer's medians, which Table 181's slowest runs exceed about twice.*

| Case | What changes | Main thread (ms of each second) | What it costs |
|---|---|---|---|
| Before F | A shift for every slice, a frame for every message | 450 | — |
| F, small fixes (built) | One shift a message; the shift in one pass; frames only on a change | 295 | Nothing that shows; the checks cover the shift |
| A, a layer of its own | The frame's passes go to the compositor | 355 without F; 200 with F | Three canvases kept in place; the compositor blends two more layers; the render check reads layers |
| B, a worker | The window's drawing leaves the main thread | The forwarding only; the worker carries 295, or 200 with A | `wf3d.js` without `document` in the worker; a stand-in in the Node checks |
| C, a group of its own | The window may run on another thread or process | 295, perhaps elsewhere | Rows by `BroadcastChannel`, copied; the window no longer closes with the main page; not guaranteed |
| D, WebGL2 | The graphics processor draws every slice at every frame | A few calls a frame; the graphics processor's work not measured | Needs a graphics processor; the 2D fallback kept; context loss; new checks |
| E, WebAssembly | The bins' reduction in WebAssembly | Unchanged within microseconds | A second build for nothing measurable |
| G, fewer pixels | The picture at $q$ of the device resolution | Falls by $q^2$; at 150 % the larger screen's picture takes the middle example's 295 | Softer lines; a parameter |
| H, fewer slices | One slice every $k$ rows by default | 154 at $k = 4$ with F | The stack spans $k$ times the time; a parameter |

### 150.5 What to measure in the user's browser, and the question for the user

Which case pays most depends on what the user's browser does, which the measurements here cannot tell:

1. Whether it draws and composites on a graphics processor: the page `edge://gpu` (`chrome://gpu` in Chrome), its
   Graphics Feature Status, the rows Canvas, Compositing, Rasterization and WebGL2, "Hardware accelerated" or
   "Software only". Drawing on the processor, Table 354 holds and A and B matter most. On a graphics processor the
   passes are cheap and the thread's remaining cost is the scripts and the recording, so that B matters for the main
   page and D opens new views at little cost. On this PC a headless Edge with the graphics processor allowed reports
   `gpu_compositing`, `2d_canvas` and `rasterization` enabled on its Intel Iris Xe Graphics (Section 153.1), and for
   that section's streaming plot at a pixel ratio of 2 the renderers took 3.0 % of a core against 71.9 % with
   `--disable-gpu`, while the GPU process took 69.9 % against 15.1 % (Table 360): the drawing leaves the page's
   thread, and most of its processor time moves to the GPU process rather than going away. The waterfall's own costs
   with the graphics processor allowed can therefore be measured on this PC, by `wf_shift_bench.py` with its
   `--disable-gpu` flag left out; that has not been done.
2. Where the time goes: the browser's task manager (Shift+Esc), the processor's share of the process that holds the
   main page and the window, and of the GPU process, with the 3D window open and shut.
3. The rates and the size: the spectrogram's FFT length, overlap and the sample rate give $r$ (its heading names the
   row interval), and the window's size with the screen's scaling gives $A$.
4. If wanted, a line in the window's console, built on request, with the time its scripts spend in `addSlice` and in
   `draw` each second and the frames it drew; with drawing on a graphics processor the scripts' time leaves out the
   drawing itself, so the task manager's figure stays the measure of the whole.

Case F is built (Section 150.6) and takes about a third off at the defaults. Beyond it, A and B together take the
window's drawing off the main page's thread and its frame's passes off any thread of the page, with the present 2D
drawing and its checks kept; D is the way to views beyond the oblique one, with a graphics processor and the 2D drawing
kept beside it; E gains nothing measurable; G and H are parameters for the user to set.

### 150.6 Case F as built: one shift a message, the shift in one copy, frames only on a change

The user asked for the small fixes first. As built:

- `wf3d.js`: `Wf3d.shift(spare, pic, g, k)` moves the picture $k$ steps toward the front in one `drawImage` with the
  operation `copy`, then clears the bands of $k\,\Delta y$ rows at the top and $k\,\Delta x$ columns at the right, a
  few rows and columns, so that a browser that kept what lay there outside the copy would still show them clear;
  `Wf3d.drawBehind` draws the $k$ slices that come to the places $k - 1$ down to 0, front to back, with Destination
  Over; the slices' heights go into one kept buffer (`Wf3d.buffer`); and the zoom window's stack (`Wf3d.stack().add`)
  takes the number of new slices, 1 for its rows.
- `waterfall.js`: `keepSlice` keeps each new slice as before, with the slices kept and the drops reported of Section
  142.4, and `addSlices` moves the picture once for all the slices that one message brings (`addSlice` is one slice
  alone); `takeRows` asks for a frame only when a slice was added, the stack started again, or the row ends the stale
  mark, the stale test being one function (`stale`) for the frame and the message.
- `zoomspectrum.js`: a new row hands the shift only the newest slice (`newest3d`) instead of every slice kept
  (Section 150.3).
- The picture's key, built as a string at every frame, and the two gradients of each slice coloured by level were
  left as they were: they cost microseconds.

The checks. `frontend/checks/waterfall_page_check.js` (142 checks) now checks the copy with `copy` and the bands after
it, a message of three rows moved by one copy of three steps with its slices drawn behind from the front one to the
back one and one frame for it, and no frame for rows that add no slice; `zoomspectrum_page_check.js` and
`zoom_logic_check.js` pass unchanged. `frontend/checks/waterfall_render_check.py` compares, in a headless Edge, the
picture the shift made with a full repaint after one row (largest difference 4.1 of 255 as shown, no pixel above 8),
after three rows in one message (7 of 255, none above 8; the spare canvas then held an older picture, which the copy
left nowhere) and with slices past the front (10 of 255, one pixel above 8 of 413 436 painted, within the check's share
of $5 \times 10^{-4}$).

The parts of the drawing were timed apart by `scripts_archive/waterfall_speed/wf_shift_bench.py` in a headless Edge
drawing on the processor, at the render check's window and at a viewport of 2560 by 1350 CSS pixels (Table 356). The
first of the three rounds was up to twice as slow as the others in each run, so the medians are given. Three things came
out of it. A new slice drawn behind what is there costs 2.29 and 2.49 times the same slice drawn over in a repaint; the
first form of the model had taken it as a sixtieth of a repaint and so given the shift more of the slice's time than it
has (Section 150.1 now rests on Table 356). The one copy with `copy` costs 0.62 of the clear and the copy at the check's
window and 0.80 at the larger one, and three steps cost what one does; a second run at the larger picture, an hour later
on a busier computer, gave 2.04 ms for the clear and the copy and 2.19 ms for the one copy, so that at that size the one
copy's saving lies within the spread between runs, while the saving of one shift for three slices does not depend on it
(that run: 5.91 ms for one slice, 11.50 ms for three). And every part grows with the picture's pixels, not with the
slices' columns.

From Table 356, a message's own cost and each slice's drawing follow from `addSlice` and `addSlices` of three:
$t_0 + t_1 = 0.875$ ms and $t_0 + 3\,t_1 = 1.903$ ms at the check's window, so that
$t_1 = (1.903 - 0.875)/2 = 0.514$ ms and $t_0 = 0.875 - 0.514 = 0.361$ ms; at the maximised window
$t_1 = (6.485 - 3.418)/2 = 1.53$ ms and $t_0 = 3.418 - 1.53 = 1.88$ ms. Before case F a slice cost the old shift, its
drawing behind and the window's work, $0.439 + 0.438 + (0.875 - 0.274 - 0.438) = 1.040$ ms at the check's window and
$1.864 + 1.508 + (3.418 - 1.498 - 1.508) = 3.784$ ms at the maximised one. At the spectrogram's defaults, $r = 93.75$
slices and $m = f = 30$ messages and frames a second, $\bar{k} = 3.125$:

- at the check's window, before case F by Eq. (536) $93.75 \times 1.040 + 30 \times 0.814 = 97.5 + 24.4 = 121.9$ ms
  of each second, and as built by Eq. (537)
  $30 \times (0.361 + 3.125 \times 0.514) + 30 \times 0.814 = 59.0 + 24.4 = 83.4$ ms, 32 % less;
- at the maximised window, $93.75 \times 3.784 + 30 \times 3.162 = 354.8 + 94.9 = 449.7$ ms before, and
  $30 \times (1.88 + 3.125 \times 1.53) + 30 \times 3.162 = 200.3 + 94.9 = 295.2$ ms as built, 34 % less
  (Figure 439).

What remains at the maximised window is 200 ms of each second for the slices, most of it their drawing behind the
picture, which a slice needs however the shifts are made, and 95 ms for the frames, which case A would take off the
main thread; case B would take all of it off the main page's thread. One slice every four rows (case H) would bring it
to 154 ms. Frames only on a change save nothing at the defaults, where every message brings slices, and one frame for
every message that brings none at One slice every above 1.

*Table 356. The 3D waterfall window's drawing taken apart, in a headless Edge drawing on the processor on the Windows
computer, by `scripts_archive/waterfall_speed/wf_shift_bench.py`: each part 200 times (a frame 50 times), each
followed by `getImageData` of one pixel of the canvas drawn, which makes the browser draw what was recorded; the
median of three rounds' means, in ms, for the render check's window of 1400 by 900 CSS pixels and a viewport of 2560
by 1350, the stack holding 150 and 138 slices of 613 and 1537 columns; the last column the second over the first,
against 3.43 times the pixels and 2.51 times the columns.*

| Part | 972 by 800, 777 600 pixels | 2132 by 1250, 2 665 000 pixels | Ratio |
|---|---|---|---|
| The shift before case F: the spare canvas cleared, the picture copied with source-over | 0.439 | 1.864 | 4.25 |
| The shift as built, one step: one copy with `copy`, the bands cleared | 0.274 | 1.498 | 5.47 |
| The shift as built, three steps | 0.286 | 1.462 | 5.11 |
| One slice drawn behind (destination-over), as a new slice is | 0.438 | 1.508 | 3.44 |
| The same slice drawn over (source-over), as in a repaint | 0.191 | 0.606 | 3.17 |
| A frame without a repaint | 0.814 | 3.162 | 3.88 |
| `addSlice`: one slice with its shift and the window's work | 0.875 | 3.418 | 3.91 |
| `addSlices`: three slices of one message, one shift | 1.903 | 6.485 | 3.41 |
| The flush alone (`getImageData` of one pixel) | 0.003 | 0.004 | — |

### 150.7 The picture at fewer pixels (case G): low-power drawing does it already, the picture alone costs more

The user asked what case G would change, and whether it could be a light default, an option, or simply a choice of
resolution. Three findings settle most of it.

**Low-power drawing is case G for every page already.** The Settings dialog's Display section has Low-power drawing
(`lowPower`, off by default; interfaces.md, Section 9.7), which draws every canvas of every page at one pixel per CSS
pixel. The 3D window's plot takes its pixel ratio from it (`ScmDisplay.pixelRatio()` in `plot.js`), so on a screen
whose pixel ratio is above 1 it draws the whole window, the picture and its labels, at fewer pixels, and the browser's
compositor scales the smaller canvas up when it composites the window. On a screen of pixel ratio 1 it changes
nothing, and any lower resolution there would draw below the screen's own pixels.

**The picture alone at fewer pixels costs more than it saves when drawn on the processor.** It was tried without
changing the window's code (`scripts_archive/waterfall_speed/wf_resolution_bench.py`): in the page, the window's
geometry was given the pixel ratio times a factor $q$, so that the picture, its steps and its lines are drawn on $q$
times as many pixels each way, and the frame's copy, which draws the picture at the plot area's size in CSS pixels,
scales it back up. The shift and the slices fell with the pixels, three slices from 14.59 to 3.05 ms at a pixel ratio
of 2, but the frame's copy of the picture took 18.99 ms against 2.09 ms for the copy of the same size, with image
smoothing on, and 19.93 ms with it off: the browser drawing on the processor scales an image about nine times as slowly
as it copies one. At the defaults the window then needs $30 \times (3.05 + 24.86) = 837$ ms of each second against
$30 \times (14.59 + 5.86) = 613$; at a pixel ratio of 1, 804 ms with the picture held to one million pixels and 741 ms
at half the pixels each way, against 486. The picture alone at fewer pixels gains only where the compositor scales it
instead of the frame's copy, which needs the picture as a canvas element of its own, case A's layer.

**Low-power drawing, measured, saves about three quarters.** At a pixel ratio of 2 it took three slices in 3.83 ms
and a frame in 0.95 ms, $30 \times (3.83 + 0.95) = 143$ ms of each second at the defaults against 613, 4.3 times less,
as the main page's own measurement found for that page (39.6 % of the main thread at density 2 and 16.6 % with
low-power drawing; performance_review.md, "Measured after the changes"). What it costs is in Figure 440: the lines and
the labels are softer, and the slices have half as many columns, so that the detail of a spectrum finer than two device
pixels merges into the largest bin of each column. At a pixel ratio of 1.25 or 1.5 the canvas is scaled by that ratio,
not a whole number of pixels, and comes out softer than at 2.

Table 357 gives the trial's times. They are one run's, about 1.8 times those of Table 356's run at the same picture
(three slices in 11.94 ms at full resolution against 6.49 ms), because the computer was busier: a run of
`wf_shift_bench.py` just after gave 11.50 ms. The cases are compared within the run.

*Table 357. The 3D waterfall window with its picture at fewer pixels, tried in a headless Edge drawing on the processor
by `scripts_archive/waterfall_speed/wf_resolution_bench.py` (the render check's made-up rows; the medians of three
rounds of 100 messages of three slices and 50 frames, each followed by `getImageData` of one pixel), in ms; the last
column $30 \times$ (three slices + a frame), the window's drawing at the spectrogram's defaults, three slices taken for
the defaults' 3.125 a message.*

| Window and pixel ratio | Case | Picture (device pixels) | Plot canvas | Three slices | A frame | The frame's copy of the picture | At the defaults (ms of each second) |
|---|---|---|---|---|---|---|---|
| 1400 by 900, 2 | Full resolution (now) | 1944 by 1600 | 2088 by 1636 | 14.59 | 5.86 | 2.09 | 613 |
| 1400 by 900, 2 | Low-power drawing: the whole canvas at one pixel per CSS pixel | 972 by 800 | 1044 by 818 | 3.83 | 0.95 | 0.40 | 143 |
| 1400 by 900, 2 | The picture alone at one pixel per CSS pixel ($q = 1/2$) | 972 by 800 | 2088 by 1636 | 3.05 | 24.86 | 18.99 | 837 |
| 2560 by 1350, 1 | Full resolution (now) | 2132 by 1250 | 2204 by 1268 | 11.94 | 4.27 | 1.69 | 486 |
| 2560 by 1350, 1 | The picture alone at one million pixels ($q = 0.6126$) | 1306 by 765 | 2204 by 1268 | 4.92 | 21.87 | 19.01 | 804 |
| 2560 by 1350, 1 | The picture alone at half the pixels each way ($q = 1/2$) | 1066 by 625 | 2204 by 1268 | 4.53 | 20.17 | 15.65 | 741 |

![Figure 440](figures/framework_wf_resolution.png)

*Figure 440. The 3D waterfall window at a pixel ratio of 2, the same two regions at the screen's own pixels: the
slices near the 1.6 kHz peak and the newest slice's time label, at full resolution (now), with low-power drawing (the
whole canvas at one pixel per CSS pixel) and with the picture alone at one pixel per CSS pixel. Each region is placed
on its own peak and label, as the geometry's whole-pixel steps differ between the cases. Limited: low-power drawing
softens the lines and the labels and halves the slices' columns, the picture alone keeps the labels sharp but costs
more (Table 357). Screenshots from `wf_resolution_bench.py`; drawing:
`scripts_archive/waterfall_speed/fig_wf_resolution.py`.*

The ways to offer it, as cases for the user:

- **G-a. As it is.** Low-power drawing in the Settings dialog is the way, for every page at once; the 3D window's
  information can name it. Nothing to build, and nothing to gain at a pixel ratio of 1.
- **G-b. A resolution of the 3D window's own**, a list in its Look panel, Full (the screen's pixels) or Light (one
  pixel per CSS pixel), the window's plot taking the lower of the Display setting and its own. Light does for this
  window what low-power drawing does for all, labels included, and leaves the other pages sharp. Small to build: the
  plot takes an upper limit on its pixel ratio (`Plot` in `plot.js`), the window passes its choice, and a change resizes
  the canvas and draws every slice again. At a pixel ratio of 1 the list does nothing and can be left off. Its default
  is the user's: Full, as now, or Light on screens whose pixel ratio is 2 or more.
- **G-c. Automatic.** The window takes Light while its own drawing takes more than a share of each second over the
  last few seconds and Full again below a lower share. Where the browser draws on a graphics processor the window's own
  time stays small and it keeps Full, which is what is wanted there; but the look changes under the user's eyes, every
  change draws every slice again, and the time it measures moves by up to about twice between runs (Table 357 against
  Table 356), so that the shares need a wide margin between them.
- **With case A**, the picture alone could be Light while the axes and the labels stay sharp, the compositor scaling the
  picture's own canvas; that waits for A.
