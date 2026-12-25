## 150. The 3D waterfall's drawing passes over its whole picture five times a slice: the costs and the ways to cut them

The user found the 3D waterfall window's drawing too slow and asked for a careful look at its code in the pages, with
the ways to make it faster open, WebAssembly and WebGL among them. This section reads the drawing path from the main
page's rows to the composited window (`frontend/web/app.js`, `waterfall.js`, `wf3d.js`, `plot.js`, `display.js`),
turns the measurements of Table 181 into a model of the window's cost at any picture size and row rate (Eq. 536,
Table 354, Figure 439), shows that the window's drawing runs on the main page's own thread (Section 150.2), notes what
the zoom window's 3D view shares with it (Section 150.3), and gives the ways to cut the cost as cases, with what each
saves and what it costs (Section 150.4, Table 355, Eq. 537). Nothing in the code changed and nothing was measured
anew. The measurements are those of a headless Edge without a graphics processor; a browser that draws its canvases
on a graphics processor was not measured, and which of the two the user's browser does decides which case gains most
(Section 150.5).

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
than the picture (Figure 438). The slice's two paths add work in proportion to its columns, the floor and the labels a
fixed amount. The commit and the compositing come on top: in the main page's own trace, with the canvases drawn and
composited on the processor, they were 75 ms a second of `Commit` on the main thread and 140 ms a second of
`SoftwareRenderer::DoDrawQuad` on the compositor's thread (performance_review.md, "Where a page's time went").

![Figure 438](figures/framework_wf_passes_flow.png)

*Figure 438. What one new slice of the 3D waterfall window and the frame after it do, from the row posted by the main
page to the composited window; the dashed blocks pass over the whole picture: the shift's clear and copy, the frame's
fills of the canvas and the plot area (one block), and the picture's copy onto the plot. Limited: about five passes
over a picture-sized canvas for each slice and frame, which grow with the picture's pixels. Drawing:
`scripts_archive/waterfall_speed/fig_wf_passes_flow.py`.*

Table 181 gives what these steps cost in a headless Edge without a graphics processor, for the render check's picture
of $A_0 = 908 \times 747 = 678\,276$ device pixels with $N = 60$ slices of $M_0 = 613$ columns: a slice added by the
shift, $t_\mathrm{slice}$, a frame, $t_\mathrm{frame}$, and a repaint of every slice, $t_\mathrm{rep}$, each in four
runs. A slice's own line and fill is a sixtieth of the same run's repaint (Section 80.7), and the shift is the rest of
the slice's time. Per pixel of the picture and per column, each run gives the shift's cost
$b_s = (t_\mathrm{slice} - t_\mathrm{rep}/60)/A_0$, a slice's line and fill $t_s = t_\mathrm{rep}/(60 M_0)$ and a
frame's cost $b_f = t_\mathrm{frame}/A_0$. For the first run, $t_\mathrm{rep}/60 = 21.92/60 = 0.365$ ms, so that
$b_s = (2.11 - 0.365)\ \mathrm{ms}/678\,276 = 2.57$ ns, $t_s = 0.365\ \mathrm{ms}/613 = 0.596\ \mu\mathrm{s}$ and
$b_f = 1.38\ \mathrm{ms}/678\,276 = 2.03$ ns. The four runs give $b_s$ from 1.00 to 2.68 ns, $t_s$ from 0.47 to
0.75 µs and $b_f$ from 1.98 to 2.32 ns; the fourth run was the fastest in every term, as the computer's load moved
(`scripts_archive/waterfall_speed/wf_cost_model.py`). With $r$ new slices and $f$ frames a second, the window's
drawing then takes

$$C = r\,(b_s A + t_s M) + f\,b_f A \tag{536}$$

of each second on the renderer's main thread, with $A$ the picture's device pixels and $M$ its front slice's columns;
with $b_s$ and $b_f$ in ms per pixel and $t_s$ in ms per column, $C$ is in ms of each second. The first term grows
with the slices, the second with the frames. Eq. (536) gives Section 80.7's numbers again at the render check's
picture with a frame for each of its 23.4 slices a second, as it is built from them:
$23.4 \times (2.11 + 1.38) = 81.7$ ms of each second for the first run, 54.1 to 90.1 ms for the four.

The render check's rate is not the program's default. The spectrogram's defaults are 2048 points with Hann and 75 %
overlap (interfaces.md, Section 8.7), a new row every $2048 \times (1 - 0.75) = 512$ frames, 10.7 ms at 48 kHz, so
$r = 48\,000/512 = 93.75$ rows a second; at 96 and 192 kHz the segments would come faster than 100 a second, and 2 or
4 of them are averaged into each row (interfaces.md, Section 8), 93.75 rows a second again. The gateway sends the rows
at its update rate, 30 messages a second by default, all rows made since the last message in one (interfaces.md,
Section 8), and the window draws a frame for each message, so that at the defaults $r = 93.75$ and $f = 30$: about
three shifts of the whole picture for each frame shown. With One slice every $k$ rows, $r$ falls by $k$ but $f$ does
not, since the window draws a frame for every message (step 2).

The picture grows with the window and with the screen's scaling. Table 354 takes three examples: the render check's
picture; a window maximised on a screen of 2560 by 1440 pixels at a scaling of 100 %, its viewport taken as 2560 by
1350 CSS pixels and the side panel and the margins as wide and as high as in the check's window of 1400 by 900 CSS
pixels (492 and 153 CSS pixels), so that the picture is $(2560 - 492) \times (1350 - 153) = 2068 \times 1197$ device
pixels, $A = 2\,475\,396$; and the same window on a screen of 3840 by 2160 pixels at 150 %, 1.5 times as many device
pixels each way, $3102 \times 1796$, $A = 5\,571\,192$. The slices' columns are kept in the check's proportions,
$M = M_0 \sqrt{A/A_0}$, as in Figure 439. The window's own geometry (Section 80.7, at 45° with $\eta = 0.55$) gives the
two larger pictures 1537 and 2335 columns instead of 1171 and 1757, which adds at most
$93.75 \times 0.754\ \mu\mathrm{s} \times (2335 - 1757) = 40.9$ ms a second, 2.1 % of the largest $C$ in the table.
Since Section 142.4 the picture also reaches under the plot's left and lower margins, a little more than the plot
area that Table 181 measured.

*Table 354. The 3D waterfall window's drawing time on the renderer's main thread by Eq. (536), in ms of each second,
for three pictures and two rates, each a range over the four runs of Table 181 (a headless Edge drawing on the
processor): the slices' term $r\,(b_s A + t_s M)$, the frames' term $f\,b_f A$ and their sum $C$; above 1000 the window
needs more than the whole thread. From `scripts_archive/waterfall_speed/wf_cost_model.py`.*

| Picture | Device pixels, $A$ | Columns, $M$ | Slices $r$ and frames $f$ a second | Slices' term | Frames' term | $C$ |
|---|---|---|---|---|---|---|
| The render check's, 908 by 747 | 678 276 | 613 | 23.4 and 23.4 (Table 181's rows) | 23 to 53 | 31 to 37 | 54 to 90 |
| The render check's, 908 by 747 | 678 276 | 613 | 93.75 and 30 (the defaults at 48 kHz) | 91 to 214 | 40 to 47 | 131 to 261 |
| Maximised on 2560 by 1440 at 100 %, 2068 by 1197 | 2 475 396 | 1171 | 23.4 and 23.4 | 71 to 176 | 114 to 134 | 185 to 310 |
| Maximised on 2560 by 1440 at 100 %, 2068 by 1197 | 2 475 396 | 1171 | 93.75 and 30 | 285 to 705 | 147 to 172 | 431 to 877 |
| Maximised on 3840 by 2160 at 150 %, 3102 by 1796 | 5 571 192 | 1757 | 23.4 and 23.4 | 150 to 380 | 258 to 302 | 408 to 682 |
| Maximised on 3840 by 2160 at 150 %, 3102 by 1796 | 5 571 192 | 1757 | 93.75 and 30 | 602 to 1524 | 330 to 387 | 932 to 1911 |

At the defaults the shifts dominate: in the middle example the slices' term is 285 to 705 ms of each second, of which
the slices' own paths are only 52 to 83 ms, $93.75 \times 0.472\ \mu\mathrm{s} \times 1171 = 52$ ms in the fastest
run and $93.75 \times 0.754\ \mu\mathrm{s} \times 1171 = 83$ ms in the slowest. A window maximised on a screen of
2560 by 1440 then needs 0.43 to 0.88 of a thread for its drawing alone, and on a screen of 3840 by 2160 at 150 % 0.93
to 1.91 of it, more than the whole thread in three of the four runs: the frames then fall behind and, as Section 150.2
shows, the main page's with them. These are the costs of drawing on the processor. In a browser that
draws its canvases on a graphics processor the clears, the copies and the fills run there, from commands that the
main thread records, and $b_s$ and $b_f$ on the main thread shrink to the recording's cost; by how much was not
measured.

![Figure 439](figures/framework_wf_cost.png)

*Figure 439. The 3D waterfall window's drawing time on the renderer's main thread against the picture's size, by
Eq. (536) with the coefficients of Table 181's four runs: a band from the fastest to the slowest run for Table 181's
23.4 slices a second with a frame for each and for the spectrogram's defaults at 48 kHz, 93.75 slices and 30 frames a
second; dashed, the geometric middle of the same runs with cases A and F of Section 150.4 (Eq. 537 with $e = 0$); the
render check's four runs as points at its picture; one whole thread as a dotted line. The columns keep the check's
proportions. Limited: at the defaults the drawing takes 0.13 to 0.26 of the thread at the check's picture and about
the whole thread or more near 6 million pixels; drawing on the processor, as measured. Drawing:
`scripts_archive/waterfall_speed/fig_wf_cost.py`.*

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

The zoom window's 3D view draws with the same module (`Wf3d.stack` in `wf3d.js`, design B), one slice for each
completed record of the zoom, at most 100 a second and usually far fewer. Its `addRow` builds the list of every slice
kept (`slices3d`) at each new row, calling `rowLevels` for each, which builds a key from three page settings for every
row before it finds the row's levels kept; the shift needs only the new slice. Its spectrogram view rebuilds its whole
image at each new row and each change (`drawSg`), every pixel from its column's largest bin. Both cost little at one
row per record and are not what makes the 3D waterfall window slow, but a change to `wf3d.js` has to keep both windows
working, and `slices3d` can pass the new slice alone. The main page's spectrogram writes one new row of its ring image
at a time (`sg.img` in `app.js`) and draws it with two copies, which grows with its plot, not with its history.

### 150.4 The ways to cut the cost, as cases

Eq. (536) names what can be cut: the number of shifts, the pixels each pass covers, the number of passes on the main
thread, and the thread itself. When the slices that one message brings are shifted together and the frame's passes
leave the main thread, the window's drawing there takes

$$C' = m\,b_s A + r\,t_s M + e\,f\,b_f A \tag{537}$$

with $m$ the shifts a second, one for each message ($m = 30$ at the defaults, against $r = 93.75$ today), and $e = 1$
while the frame is still drawn on the main thread, $e = 0$ when it is not. For the middle example at the defaults and
the first run's coefficients, a shift takes $2.57\ \mathrm{ns} \times 2\,475\,396 = 6.36$ ms, a slice's paths
$0.596\ \mu\mathrm{s} \times 1171 = 0.698$ ms and a frame $2.03\ \mathrm{ns} \times 2\,475\,396 = 5.03$ ms. Eq. (536)
gives $93.75 \times (6.36 + 0.698) + 30 \times 5.03 = 662 + 151 = 813$ ms of each second, and Eq. (537) with $e = 0$
gives $30 \times 6.36 + 93.75 \times 0.698 = 191 + 65 = 256$ ms, less than a third. The cases:

**F. Small fixes inside the present design.** (i) One shift for the slices of one message: the picture is copied once
by $k$ steps, $(-k\,\Delta x,\ k\,\Delta y)$, and the $k$ new slices are drawn behind it from the front one to the back
one. The shift copies whole pixels and Destination Over composites each new slice behind everything there, so the
picture is the one that $k$ single shifts give, pixel for pixel; at the defaults it removes two of every three shifts.
(ii) The shift in one pass: `drawImage` with the operation `copy` instead of a clear and a copy. In the HTML
Standard's drawing model the image is drawn onto an infinite transparent bitmap and composited over the whole canvas
within the clip (section 4.12.5.1.22, "Drawing model",
<https://html.spec.whatwg.org/multipage/canvas.html#drawing-model>), so `copy` also clears the band that the copy
leaves uncovered; it saves the clear, a part of $b_s$ that was not measured apart. (iii) A frame only when something
changed: today a message that adds no slice, with One slice every above 1, still draws a frame. (iv) The allocations
of each slice (a new `Float32Array` of its heights, the picture's key as a string at every frame, two gradients of nine
stops for each slice coloured by level) cost microseconds; they can go with the rest, but they are not the cost.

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

**D. WebGL2: the graphics processor draws every slice at every frame** (design D of Section 80.3). The levels per
column are kept in a texture, one row of $4 M$ bytes uploaded for each slice, and each frame draws every slice that
shows, a fill and a line each as triangle strips whose heights the vertex shader reads from the texture, about
$4 M (N + j_\mathrm{max})$ vertices: at the check's $M = 613$ and the 143 slices kept there (Section 142),
$4 \times 613 \times 143 = 350\,636$ vertices a frame. The main thread issues a few calls a frame; the passes over the
pixels are the graphics processor's. It opens any view, a true rotation and perspective, steps of a fraction of a
pixel, and no pile to keep. It needs a graphics processor: Chromium has deprecated its automatic fallback to WebGL
drawn by SwiftShader on the processor, WebGL creation is to fail instead, and its documents advise a 2D canvas as the
fallback (`docs/gpu/swiftshader.md`, "Automatic SwiftShader WebGL fallback is deprecated",
<https://chromium.googlesource.com/chromium/src/+/main/docs/gpu/swiftshader.md>). The 2D design therefore stays as the
fallback, two ways of drawing to keep alike; a lost context has to be rebuilt; lines wider than one pixel have to be
drawn as triangles; the headless checks, without a graphics processor, need `--enable-unsafe-swiftshader`; and the
render check's comparison of the shift with a repaint no longer covers what is drawn.

**E. WebAssembly.** The scripts' share of a slice is the reduction of its bins to columns, $O(L + M)$ operations for
$L$ bins, at the default 1025 bins microseconds; the rest is the browser's own drawing, in native code already, and
its compositing, which WebAssembly cannot reach. A rasterizer of its own in WebAssembly would still hand each picture
to the canvas with `putImageData`, a pass over the picture with its colours premultiplied, and the same commit. Even at
the longest FFTs the reduction stays small, since the spectrogram keeps a row's bytes times the rows a second the same
at any length (Table 118). Nothing measurable to gain.

**G. Fewer pixels.** The picture drawn at a fraction $q$ of the device resolution and scaled up in the frame, every
term in $A$ falling by $q^2$. Drawn in CSS pixels on the screen of 3840 by 2160 at 150 %, $q = 1/1.5$ and the picture
is $5\,571\,192/2.25 = 2\,476\,085$ pixels, the middle example's cost: 431 to 877 instead of 932 to 1911 ms of each
second at the defaults. The lines are softer on a screen with a scaling above 100 %. A software parameter: device
pixels as now; CSS pixels; or a choice in the Look panel.

**H. Fewer slices.** One slice every $k$ rows exists already, 1 by default. At the defaults, $k = 4$ gives
$93.75/4 = 23.4$ slices a second, Table 181's rate, and with F's frame only on a change the middle example's cost
falls from 431 to 877 to 185 to 310 ms of each second; the stack then spans four times the time. A software
parameter: 1 as now; a default chosen from the row interval so that slices come at most about 25 a second; or the
user's choice as now, with the cost said in the information.

*Table 355. The cases of Section 150.4 for the 3D waterfall window, with the main thread's drawing time for the window
maximised on a screen of 2560 by 1440 at 100 % at the spectrogram's defaults ($A = 2\,475\,396$, $M = 1171$,
$r = 93.75$, $f = 30$, $m = 30$), ranges over the four runs of Table 181 by Eqs. (536) and (537); drawing on the
processor.*

| Case | What changes | Main thread (ms of each second) | What it costs |
|---|---|---|---|
| Today | A shift for every slice, a frame for every message | 431 to 877 | — |
| F, small fixes | One shift a message; the shift in one pass; frames only on a change | 273 to 454 (the clear's share not counted) | Little; the render check covers the shift |
| A, a layer of its own | The frame's passes go to the compositor | 285 to 705; with F 126 to 282 | Three canvases kept in place; the compositor blends two more layers; the render check reads layers |
| B, a worker | The window's drawing leaves the main thread | The forwarding only; the worker carries today's or A and F's | `wf3d.js` without `document` in the worker; a stand-in in the Node checks |
| C, a group of its own | The window may run on another thread or process | Today's, perhaps elsewhere | Rows by `BroadcastChannel`, copied; the window no longer closes with the main page; not guaranteed |
| D, WebGL2 | The graphics processor draws every slice at every frame | A few calls a frame; the graphics processor's work not measured | Needs a graphics processor; the 2D fallback kept; context loss; new checks |
| E, WebAssembly | The bins' reduction in WebAssembly | Unchanged within microseconds | A second build for nothing measurable |
| G, fewer pixels | The picture at $q$ of the device resolution | Falls by $q^2$; at 150 %, 431 to 877 for the larger screen | Softer lines; a parameter |
| H, fewer slices | One slice every $k$ rows by default | 185 to 310 at $k = 4$ with F | The stack spans $k$ times the time; a parameter |

### 150.5 What to measure in the user's browser, and the question for the user

Which case pays most depends on what the user's browser does, which the measurements here cannot tell:

1. Whether it draws and composites on a graphics processor: the page `edge://gpu` (`chrome://gpu` in Chrome), its
   Graphics Feature Status, the rows Canvas, Compositing, Rasterization and WebGL2, "Hardware accelerated" or
   "Software only". Drawing on the processor, Table 354 holds and A, B and F matter most. On a graphics processor the
   passes are cheap and the thread's remaining cost is the scripts and the recording, so that B matters for the main
   page and D opens new views at little cost.
2. Where the time goes: the browser's task manager (Shift+Esc), the processor's share of the process that holds the
   main page and the window, and of the GPU process, with the 3D window open and shut.
3. The rates and the size: the spectrogram's FFT length, overlap and the sample rate give $r$ (its heading names the
   row interval), and the window's size with the screen's scaling gives $A$.
4. If wanted, a line in the window's console, built on request, with the time its scripts spend in `addSlice` and in
   `draw` each second and the frames it drew; with drawing on a graphics processor the scripts' time leaves out the
   drawing itself, so the task manager's figure stays the measure of the whole.

Whatever the answers, F changes nothing that shows and removes two of three shifts at the defaults. Beyond it, A and B
together take the window's drawing off the main page's thread and its frame's passes off any thread of the page, with
the present 2D drawing and its checks kept; D is the way to views beyond the oblique one, with a graphics processor
and the 2D drawing kept beside it; E gains nothing measurable; G and H are parameters for the user to set.
