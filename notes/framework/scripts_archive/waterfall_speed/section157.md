## 157. The 3D waterfall with the graphics processor allowed: the page keeps a tenth of a core, and the whole falls by a third or more

The user asked for the 3D waterfall window to be measured with the graphics processor, after Section 150.5 noted that a
headless Edge on this PC draws on its Intel Iris Xe once allowed. Section 150's costs were all of drawing on the
processor; this section measures the window as it streams at the spectrogram's defaults, by the processor time of
Edge's processes with the graphics processor off and on, as Section 153.1 measured the low-power plots. Nothing in the
code changed.

### 157.1 How it was measured

`scripts_archive/waterfall_speed/wf_gpu_cost.py` opens the window alone in a headless Edge, fills it with the render
check's made-up rows (2049 bins, 40 as the answer to its request and 110 more, so that the stack and the slices past
its front are there), keeps 96 of those rows in the page and posts them as the main page does at the defaults: 30
messages a second, 93.75 rows a second, 3 or 4 rows a message, each message's rows copied into a new array and handed
over. It counts the window's draws and the slices it adds by wrapping `draw` and `addSlices` in the page. For each of
three windows it waits 3 s, then takes the processor time of Edge's processes by kind over 10 s with psutil, three
times, and gives the medians in % of one core: the renderers, which hold the page and its scripts, the GPU process,
and the others. Once with `--disable-gpu`, where Edge reported `gpu_compositing` and `rasterization` as
`disabled_software` and `2d_canvas` as `unavailable_software` on Microsoft's Basic Render Driver, and once with the
graphics processor allowed, where it reported all three `enabled` on the Intel Iris Xe Graphics (`SystemInfo.getInfo`
on the browser's own target).

*Table 376. The processor time of Edge's processes while the 3D waterfall window draws a stream at the spectrogram's
defaults in a headless Edge, in % of one core, the medians of three rounds of 10 s, with the drawing and the
compositing on the processor and with the graphics processor allowed, and the frames and slices a second it kept.
Script: `scripts_archive/waterfall_speed/wf_gpu_cost.py`.*

| Window, pixel ratio | Picture (device pixels) | Processor: renderers | GPU process | Other | All | Graphics processor: renderers | GPU process | Other | All | Frames a second | Slices a second |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1400 by 900, 1 | 972 by 800 | 33.2 | 8.9 | 9.0 | 51.2 | 9.8 | 14.3 | 6.5 | 30.7 | 30.9 and 31.1 | 94.8 and 94.8 |
| 1400 by 900, 2 | 1944 by 1600 | 75.4 | 19.9 | 0.3 | 95.7 | 9.3 | 56.4 | 0.5 | 66.2 | 30.2 and 30.8 | 92.5 and 94.7 |
| 2560 by 1350, 1 | 2132 by 1250 | 63.7 | 10.4 | 0.3 | 74.4 | 11.7 | 30.8 | 0.6 | 43.1 | 31.1 and 31.0 | 94.9 and 94.8 |

![Figure 469](figures/framework_wf_gpu_cost.png)

*Figure 469. The processor time of Edge's processes for each window of Table 376, stacked by process, with the drawing
on the processor (left of each pair) and with the graphics processor allowed (right, paler): the renderers, which hold
the page, keep about a tenth of a core with the graphics processor whatever the window, and what grows with the
picture moves to the GPU process. Good: the waterfall no longer loads the thread it shares with the main page, and the
whole costs a third or more less. Drawing: `scripts_archive/waterfall_speed/fig_wf_gpu_cost.py`.*

### 157.2 What the runs show

- **The page keeps a tenth of a core whatever the window.** With the graphics processor the renderers took 9.8, 9.3
  and 11.7 % of a core for the three windows, against 33.2, 75.4 and 63.7 % with the drawing on the processor. What
  stays in the page is its scripts: the rows' copies, the column levels and the drawing commands it records; the passes
  over the picture's pixels have left it. Since the main page's scripts run on the same thread (Section 150.2), on such
  a computer the waterfall takes little from it.
- **What grows with the picture moves to the GPU process.** The GPU process took 14.3, 30.8 and 56.4 % for pictures of
  777 600, 2 665 000 and 3 110 400 device pixels, against 8.9, 10.4 and 19.9 % without the graphics processor; the
  1400 by 900 window at a pixel ratio of 2 also has the largest plot canvas, 2088 by 1636 pixels.
- **The whole falls by a third or more.** All of Edge took $30.7/51.2 = 0.60$, $66.2/95.7 = 0.69$ and
  $43.1/74.4 = 0.58$ of what it took with the drawing on the processor.
- **Every case kept up.** The window drew 30.2 to 31.1 frames and added 92.5 to 94.9 slices a second, the defaults'
  93.75, with and without the graphics processor. That is this computer in a headless Edge; a slower computer, a
  Raspberry Pi among them, was not measured.
- **These are whole processes, not the drawing alone.** The renderers' share holds the rows' copies, the commit of each
  frame to the compositor and the renderer's raster threads besides the main thread's drawing, which is why the
  maximised window's 63.7 % on the processor exceeds the 295 ms of each second that Section 150.6 found for its drawing
  alone (and run-to-run spread of up to about twice, Section 150.7). The others' 9.0 and 6.5 % in the first window of
  each run are Edge's own start-up work still running; the later windows show 0.3 to 0.6 %.
- **The main page's spectrogram saves less.** Measured the same way in Section 156.6 (Table 375), its stream at the
  defaults took Edge's processes 27 to 46 % of a core on the processor and 30 to 39 % with the graphics processor, a
  clear saving only at a pixel ratio of 2. The spectrogram puts one row into its picture at a time and copies the
  picture once a draw, while the 3D window moves its whole picture and draws its slices behind it at every message, so
  that more of its work is passes over pixels, which the graphics processor takes.

### 157.3 What it means for the ways of Sections 150.4 and 150.7

Where the browser draws on the graphics processor, as a headless Edge does on this PC once allowed (the user's own
browser's status is what `edge://gpu` shows, Section 150.5):

- **Cases B and C** would free the main page's thread of the tenth of a core the waterfall leaves there; little to
  gain. Where the drawing stays on the processor they matter as Section 150.4 gives.
- **Case A**'s gain was the frame's passes on the main thread; with the graphics processor those passes are its work,
  and what the layers would change in the GPU process was not measured.
- **Case G**: what grows with the pixels is the GPU process's time, 14.3 % for the smallest picture against 56.4 % for
  the largest, so fewer pixels still lower the whole; low-power drawing at a pixel ratio of 2 would bring the 1400 by
  900 window toward the ratio-1 window's figures, an expectation not measured.
- **Case D**, WebGL, draws every slice at every frame on the graphics processor instead of moving a picture; Table 376
  is the canvas path's figures, against which Section 156's design can be measured.
