# Performance review of ordinary Canvas 2D charts

Static review of `134e0674`, 27 December 2026. This note covers the browser's ordinary Canvas 2D traces,
axes and cursor readouts. It concentrates on Scope, Spectrum, FRA, X–Y, the Lock-in strip and the Meters trend.
The spectrogram image, waterfall and WebGL renderers are outside this review.

## Implementation on `drawing-optimization`

All seven items have implementations. The original analysis below describes the starting point at `134e0674`.
Its source links now point to the corresponding functions on this branch. The operation counts illustrate
the algorithms. Timing and whole-browser CPU comparisons remain open.

| Item | Commits | What to review |
| --- | --- | --- |
| 1 | `4abad646`, `d9ab7998` | [Octave levels](../../frontend/web/app.js#L365) are shared within a draw. The separate Band power readout follows the newest accepted spectrum at display cadence even if its plot is hidden. |
| 2 | `359dad0d` | Scope edits and the FRA frequency cursor request only the affected plots. An animation callback left empty by an immediate resize consumes no redraw allowance. |
| 3 | `fbe8a085`, `742d8628` | [Column runs](../../frontend/web/plot.js#L1203) survive frame changes. [Reduced levels](../../frontend/web/plot.js#L1226) and home maxima belong to one frame. Signed cross power is converted at extrema and at both interpolation neighbours with float32 rounding. |
| 7 | `7f145680`, `7935a81c` | The first Lock-in line records columns and timing gaps for the others. Each line keeps its own breaks. Both plot implementations avoid redundant canvas and tile dimension assignments. |
| 4 | `390e3fcb`, `c41c4d27` | The FRA cursor searches ordered grids by bisection. A [prepared plot](../../frontend/web/fra.js#L2733) survives cursor requests. A simultaneous ordinary request for that plot forces fresh curves, units and bounds. |
| 5 | `4db582f9`, `4382e7f7`, `f25dfefd` | [Scope grids](../../frontend/web/plot.js#L1115) use a 32 MiB retention limit per wide frame, excluding scratch arrays. Excess channels are reconstructed on demand. Ordinary sample paths keep guard points. [X–Y](../../frontend/web/xy.js#L359) reuses converted samples, bounds and centred statistics. |
| 6 | `cea50907`, `f7fbca9a` | Scope and Spectrum use clipped CSS crosshairs. Moving them reads the frame saved with the axes. New data, resized axes and changes in readout height still redraw the plot. |

All 33 frontend JavaScript check scripts passed. The headless browser checks for tiles, kept margins, zoom
and plot readouts also passed with synthetic data. The tests compare ordered spectrum drawing commands,
check replacement frames of the same size, and exercise fractional and tiled display scales. For the
18–19 kHz example below the test counts 10,923 column evaluations on a new map and checks that an
off-screen peak still sets the home maximum. Separate map reuse tests count zero column evaluations
when the geometry is unchanged. Live audio hardware and frame times were outside these checks.

## Audit before the merge into main

The user asked for an audit of `drawing-optimization` before its merge into main. The branch's fifteen commits,
`4abad646` to `2a54d081` on `852d97f5`, change sixteen files: the pages' drawing code, six checks and this note. The
audit read every change against the code it replaces and found no defect, and the merge with main at `8a355c19` has no
conflict. It checked the following points.

- The spectrum's column runs (`spectrumWindow`, `spectrumColumns`, `spectrumEnvelope`) reproduce `spectrumPath`: the
  same inclusive limits at both edges, the same interpolation at the left edge with both neighbours converted first,
  the same split of a column at a gap, and the same order of each column's highest and lowest value. The map's key
  holds everything `X` reads (the number of bins, the first frequency, the spacing, both limits, linear or log, the
  CSS width, home or zoom), and a row's reduction is kept for one frame, one gain of the signed cross row and one
  choice of gaps. Offsets and units apply when drawing, through `Yof`, so they need no key.
- Linear Auto's home maxima stay on the frame object, keyed by the home range, so a peak outside the zoom still sets
  Top; visibility, units and offsets apply after the cache.
- The scope's reconstruction grids live on each wide frame object, whose samples never change, within 32 MiB per frame.
  The reused scratch arrays never alias a stage's input with its output, and the final grid is never a scratch array.
  The zoomed sample range starts minimum-maximum pairs at an even index and pads the view by six CSS pixels, with one
  sample more on the left and two on the right.
- The Lock-in strip's shared columns and breaks depend on the frames' times alone: each frame's index, column and break
  are recorded before the only skip that depends on a line's value.
- The X–Y samples, their bounds and their statistics are used only within one draw, so reusing their storage for the
  next trace cannot change a picture that is still held.
- The FRA cursor's bisection returns the scan's index on a strictly increasing positive grid, a tie going to the earlier
  point as before, and falls back to the scan on any other grid. The order check is kept per grid array, and every
  result arrives as a parsed message with arrays of its own. A cursor request replays a prepared plot only when no
  ordinary request for that plot is due and its result has not changed.
- The scheduler marks whatever names it is given, so `band`, `scope-cursor` and `spectrum-cursor` reach the draw
  callback. The band readout covers every channel of the frame whatever the spectrum's ticks, so the narrower requests
  of those ticks lose no update. Skipping a canvas dimension that does not change keeps the context, and `resize` still
  paints the backdrop over the whole canvas.

All 33 Node page checks pass on the merged pages. The headless render checks, the builds and a live run were not
repeated for the merge.

## Original review

**First, reuse the octave bands within one frame and stop redrawing unrelated plots.** For large FFTs, separate
the spectrum's bin geometry from the levels in a particular frame. For interaction with a held measurement, keep
the prepared trace or curve and update the cursor. These address different workloads. A cache of the last trace
has no hits when every draw receives new data.

## Priorities for review

| Order | Change | Where it pays | What to verify first |
| --- | --- | --- | --- |
| 1 | Compute octave bands once per shown input in a draw | Spectrum, fractional octaves with linear Auto | Two integrations become one. Preserve the home range and density units. |
| 2 | Request only affected plots and skip an empty scheduled draw | Trigger drag, FRA cursor and resize | Count calls to the actual draw functions, including after `now()`. |
| 3 | Share the spectrum column map, then reuse reduced traces for an unchanged frame | Long FFTs, several channels, log axes, zoom and Hold | Compare the exact ordered drawing commands, especially gaps and boundary bins. |
| 4 | Retain prepared FRA curves and use ordered frequency lookup | Moving across smoothed measurements and overlays | Count calls to smoothing and verify the same point is selected on each grid. |
| 5 | Reuse the scope's reconstruction grid and X–Y's converted samples | Redraws between acquisitions, deep zoom and persistence fade | Check each cache against a new trace with identical dimensions. |
| 6 | Separate cursor drawing from the trace where the earlier changes leave a cost | Pointer motion on stationary traces | Compare the whole browser cost and the readout layout as well as script time. |
| 7 | Investigate shared work across long strip traces, and avoid redundant resize resets | Many demodulators or frequent resizes | Preserve breaks and extrema. Verify the canvas remains painted throughout a resize. |

## What the current drawing already saves

[display.js](../../frontend/web/display.js#L46) collects plot names in a set. The animation callback draws
the names due together, subject to the redraw limit. [app.js](../../frontend/web/app.js#L3638) replaces the
latest scope and spectrum frames on receipt. The [main draw callback](../../frontend/web/app.js#L1551)
checks each name separately. New frames may replace one another before the next draw. The same principle does
not extend to recording or to a history ring, where each incoming sample can matter.

[Plot.begin and paintMargins](../../frontend/web/plot.js#L386) already keep the margins of streaming charts
when their text, geometry and colours agree. The grid under changing traces is stroked again. Low-power mode
can put the plot area and the four sharp margins on separate tiles. CSS colours are cached and invalidated on
a theme change. The [Lock-in page](../../frontend/web/lockin.js#L167) has its own Plot implementation.

The earlier [performance review](performance_review.md#where-a-pages-time-went) found appreciable software
compositing costs and little time in the grid and labels on its test page. Its
[margin comparison](performance_review.md#painting-only-the-plot-area) reported 2.30 and 2.20 ms per frame
with two traces on a 1200 × 400 plot, before and after keeping the margins. Those are historical measurements
on a particular setup. [Framework plan §152.4](framework_plan.md#1524-why-the-grid-inside-the-plot-area-is-drawn-at-every-frame)
explains the cost of copying a full background or blending a second full plot. Keep the existing grid,
opaque canvases, snapped edges and repaint band while testing the changes below.

## 1. The spectrum integrates the same octave bands twice

In [drawSpectrum](../../frontend/web/app.js#L974), the linear axis calls `specLinAxis` with `axHome`.
With Top set to Auto, [specLinMax](../../frontend/web/app.js#L394) calls `octaveBands` on each visible input
when the octave display is enabled. The [bar drawing loop](../../frontend/web/app.js#L1039) calls it again
with the same frame, row, equivalent noise bandwidth in bins, bands per octave and home lower frequency.
Fixed linear Top and the dB view already skip the first integration. The cross row is excluded from both.

For a band with edges $f_l,f_h$, bin width $\Delta f$, and last bin frequency $f_N$, the
[current integrator](../../frontend/web/plot.js#L1279) uses the fractional overlap

$$
w_k=\frac{\max(0,\min((k+1/2)\Delta f,f_h,f_N)-\max((k-1/2)\Delta f,f_l,0))}{\Delta f}.
$$

For bins $k\ge1$ with $w_k>0$ and $d_k>-299$ dB, it accumulates $S=\sum_k w_k 10^{d_k/10}$.
It returns $L=10\log_{10}(\max(S/\mathrm{ENBW}_{\rm bins},10^{-30}))$.
Density subtracts $10\log_{10}(f_h-f_l)$ from $L$. Thus each contributing bin-band pair currently
costs two identical power evaluations on the linear Auto path. With $C$ visible inputs the number of
`octaveBands` calls falls from $2C$ to $C$ if both consumers use one result. This only halves the
integration work within that path.

**Smallest change.** Prepare a lazy per-draw list of bands per visible channel. Apply the density adjustment
once, leave calibration to each consumer and pass the same list to Auto and drawing. Retain Auto's existing
test against the home frequency range and its previous-Top hysteresis. Zoom clips the bars after integration.
Recomputing the bands from the zoom limits or applying the ordinary FFT density shift again would change the
reading. Only consider keeping the list between draws after measuring the within-draw change.

There is a separate cost before the scheduler. With Band power enabled, [showBandPower](../../frontend/web/app.js#L4569)
runs on **each accepted spectrum** [before scheduling the draw](../../frontend/web/app.js#L3653).
[bandPowers](../../frontend/web/app.js#L4540) sums whole bins by centre
for every input, even when several arrivals share a draw. It has a different definition from the octave bands.
If this readout is to follow the displayed trace, give it its own pending update on the newest frame, also
triggered by changes of band, units and bandwidth. Check its required update rate and behaviour with the
plot minimized first. Moving it inside `drawSpectrum` would lose updates at the visibility return.

## 2. Make the existing scheduler do less

- On the main page, [trigger dragging](../../frontend/web/app.js#L4143) requests all plots at the start,
  during moves and at the end. The trigger markers are on the scope. Mark `scope` for these local edits and
  retain `sendScope`, pointer capture and redraws driven by incoming data. Also check the channel tick handlers
  near `scopeTicks` and `specTicks`. Their measurement-table updates are separate from drawing the other plot.
- On the [FRA page](../../frontend/web/fra.js#L137), `redraw()` requests the response plots, polar, Nyquist
  and time. The [frequency cursor](../../frontend/web/fra.js#L2907) calls it when the selected point changes.
  The visible [time response](../../frontend/web/fra.js#L3741) has its own `timeCursorMs`. Give frequency
  cursor changes a narrower request, including moves from the loop plot and Nyquist window. Retain the wider
  request for new results, settings and history changes.
- [scheduler.run](../../frontend/web/display.js#L54) can find an empty set. A request queues a frame,
  `request.now` consumes all dirty names after a resize, then the queued frame still runs. It can update `last`
  and call `draw(emptySet)`. The main page checks membership, but [X–Y](../../frontend/web/xy.js#L37) calls
  `draw()` unconditionally. Return just after `queued = false` when `dirty.size === 0`, before cap handling
  and the write to `last`. Retain the immediate resize draw. The [scheduler check](../../frontend/checks/display_check.js#L90)
  currently **expects** the empty callback. Change that expectation deliberately and test a new request made
  between `now` and the queued frame, including with a rate cap.

## 3. Spectrum paths have two different lifetimes

[The engine](../../engine/src/live.cpp#L470) publishes $B=N/2+1$ one-sided bins, and
[the gateway](../../gateway/src/main_page.cpp#L683) passes their count and spacing to the page.
[spectrumPath](../../frontend/web/plot.js#L1150) already limits the number of vertices on a continuous trace.
It still starts at bin zero for each row, tests the frequency against the view and computes
`Math.floor(X(fr))` for every included bin. A log view repeats the frequency transform for each channel.
The min/max reduction limits canvas commands. Its input scan still grows with the FFT length.

**A narrow view near the top of a large FFT.** Take an FFT length offered by
[index.html](../../frontend/web/index.html#L360), $N=524\,288$, at $f_s=48\,000$ Hz, starting at DC.
For a view from 18 to 19 kHz, $\Delta f=f_s/N$ and $f_i=i\Delta f$. The current comparisons include
both limits, so

$$
\begin{aligned}
18\,000\le i\Delta f\le19\,000
&\quad\Longrightarrow\quad 18\,000 N/f_s\le i\le19\,000 N/f_s,\\
i_{\min}&=\lceil196\,608\rceil=196\,608,\\
i_{\max}&=\lfloor207\,530.666\ldots\rfloor=207\,530,\\
B_{\rm view}&=207\,530-196\,608+1=10\,923.
\end{aligned}
$$

The loop examines 196,608 bins below the view, 10,923 in it and one beyond it, or 207,532 iterations
per row. Eight shown rows give 1,660,256 iterations for 87,384 in-view values. On a full linear view of
width 1,200 CSS pixels, all 262,145 bins per row qualify, but the integer columns are 0 through 1,200,
including the upper endpoint. A continuous row emits at most 2,402 vertices in this example. Gaps can split
a column into several pieces.

### Geometry shared by rows and successive frames

1. Find the first frequency at least `fmin` and the first strictly above `fmax`. Binary-search the original
   expression `f.x0 + i * f.dx` for positive spacing. Keep the preceding bin available for the interpolated
   value at the left edge. A direct quotient rounded to an integer can be a bin out at an exact boundary.
2. Build runs of equal integer column once, each with its first and exclusive end index. Use the exact current
   forward mapping. The [home axis](../../frontend/web/plot.js#L1047) uses differences of base-10 logarithms.
   The [zoomed axis](../../frontend/web/plot.js#L1358) uses logarithms of ratios. Though equivalent on paper,
   rounding at an integer column can differ. Key the map by `points`, `x0`, `dx`, both limits, linear/log,
   home/zoom mapping and the actual `P.pw`. This path uses **CSS pixels**. Multiplying its width by DPR
   would change the picture.
3. On a new frame, reuse the runs for all shown rows. The extrema still require the new values. Keep the
   existing high-then-low order, single vertex for equal extrema and the clipped right endpoint. In the dB
   cross row a value at or below −299 breaks the path, even within a run. The simple first patch can keep the
   original gap-aware loop for that row. Do not join across missing values.

For $C$ continuous rows and $B_v$ in-view bins, this moves $C B_v$ column evaluations per draw to $B_v$
per **geometry change**. Min/max still visits $C B_v$ values per new frame. Long log spectra with many
channels are the natural test. For a small FFT the bookkeeping may outweigh the saving.

### Levels reused only while the same frame is displayed

The generator already [records and replays a spectrum path](../../frontend/web/generator.js#L2370).
It retains move/line flags, column positions relative to the plot and unscaled values. Adapt this for the
main spectrum, lazily per shown row, keeping just the latest frame and map. Apply offsets, ordinary monotone
level conversions, vertical range and plot origin at replay. Keep the full bins for cursor values, measurements
and export. On a miss compare the cost of recording and replaying against emitting the path directly.

Two special cases deserve explicit checks.

- [Linear Auto](../../frontend/web/app.js#L394) scans the **home** range before the displayed zoom is applied.
  Store the home maximum per row with the frame if this scan matters. A maximum taken from the zoom would let
  an off-screen peak disappear from the scale calculation. Reapply the channel visibility, units and Auto
  hysteresis. A path hit alone does not remove this scan.
- [The signed linear cross row](../../frontend/web/app.js#L1053) maps the whole `Float32Array` to
  $\operatorname{sgn}(v) K\sqrt{|v|}$ before reducing it. At $B=262\,145$ the temporary array alone is
  $4B=1\,048\,580$ bytes per draw. First reuse it for the same frame and $K$. A later version might convert
  just extrema, since the transform is increasing for positive $K$. It must still round to float32 before
  comparing converted extrema for equality and interpolate **converted** neighbours at the left edge.
  Interpolating signed power before taking its root changes that edge.

## 4. FRA cursor motion can repeat the analysis used for drawing

The [pointer handler](../../frontend/web/fra.js#L2907) compares logarithmic distances over the picked result
on every move, before checking if the point changed and before the drawing scheduler runs.
[The overlay lookup](../../frontend/web/fra.js#L748) scans again for other series on different frequency grids.
On a strictly increasing positive grid the absolute log distance decreases up to the target and increases
after it. Binary-search the insertion point and compare only its two neighbours, retaining the current first
winner on a tie. Preserve each caller's distance expression near ties. Check ordering once per grid and fall
back to the current scan for repeated, unordered or invalid frequencies. Do not sort a measurement in place.

The larger candidate is [drawResponse](../../frontend/web/fra.js#L2440). A changed cursor can rebuild
the series of every visible response plot. Depending on the view these include relative response, unwrapping,
group delay and smoothing. The [magnitude smoother](../../frontend/web/fra.js#L1350) works on power and the
[delay smoother](../../frontend/web/fra_math.js#L79) on signed values. Both advance window limits in one
direction but still revisit every contributor inside every window.

For example, suppose 2,001 finite positive-frequency points cover ten octaves at 200 intervals per octave.
At three bands per octave the half-width is $1/(2\times3)=1/6$ octave. There are
$\lfloor200/6\rfloor=33$ neighbours on each side of an interior point. Near each end, successive windows
lack 33, 32, down to one neighbour. One smoothing call therefore visits

$$
2\,001(2\times33+1)-2\sum_{j=1}^{33}j
=134\,067-33\times34=132\,945
$$

weighted terms, each with a cosine. The frequency lookup runs per pointer event, the smoothing per scheduled
draw of the affected series. They should be counted separately.

**Reuse the prepared arrays first.** Keep the last derived series per displayed result and view, building on
the [existing normalized view](../../frontend/web/fra.js#L1512). Invalidate on a new partial result even
within one run, changed reference or normalization, calibration, smoothing, phase mode, fit, gate, or an
asynchronous minimum-phase answer. Retain the existing power and delay formulas, nulls, phase branch, and
[wrap crossings](../../frontend/web/fra.js#L2811). A pointer position changes the marker and readout.
It need not enter the key of a smoothed array. Bound retention to active series, especially with long histories.

## 5. Reuse work that depends only on the latest scope or X–Y trace

### Scope reconstruction

In Auto and Auto with dots, [drawScope](../../frontend/web/app.js#L617) uses
[scopeCurvePath](../../frontend/web/plot.js#L1131) when the trace includes margins and is not min/max
pairs. For each shown channel the function builds the full eightfold reconstruction grid **before** it
intersects the valid time range with the view. The final cubic evaluations already cover only the view.

For $n$ input samples including margins, [bandlimit.js](../../frontend/web/bandlimit.js#L40) uses three
steps with $H=16,4,3$. Given $m$ inputs, a step keeps $k=m-2H+1$ original points and inserts $k-1$ half points.
Its output length is $2k-1=2m-4H+1$. For a sufficiently long trace the three lengths are

$$
m_1=2n-63,\qquad m_2=2m_1-15=4n-141,\qquad m_3=2m_2-11=8n-293.
$$

The three new Float64 arrays total $8(m_1+m_2+m_3)=8(14n-497)$ bytes per channel. Each inserted
half point sums $H$ weighted pairs, giving
$16(n-32)+4(m_1-8)+3(m_2-6)=36n-1\,237$ weighted pairs. A span of 2,048 samples with
[20 extra at each end](../../engine/src/live.h#L160) has $n=2\,088$. This gives 229,880 bytes of
array allocation and 73,931 weighted pairs per channel per grid build, before the cubic. These are allocation
and operation counts. Peak memory depends on array lifetimes.

Keep the final grid for the latest wide frame and channel, with its time origin and spacing. A vertical scale
or cursor change can reuse it, as can a time zoom on that same frame. For new frames, consider reusing two
scratch arrays for the intermediate steps. Do not retain every channel's grid indefinitely. The visible X–Y
window can [increase the requested scope length](../../frontend/web/app.js#L1575) substantially.

For Lines, Dots and min/max pairs, [scopePath](../../frontend/web/plot.js#L1081) submits the whole trace
even when zoomed. Limit iteration to the intersecting interval with enough neighbouring vertices for the clipped
segments and the dot radius. Pairs use their centres and form a connected path. Keep both values of each pair.
Do not crop the reconstruction input the same way, since each filtering step needs neighbours outside the view.
Keep the trace's fractional trigger origin, the home Auto range and raw-sample cursor semantics.

### X–Y

[draw](../../frontend/web/xy.js#L373) allocates two Float64 arrays and converts both channels every draw.
For an unreduced trace, [showStats](../../frontend/web/xy.js#L497) makes two further passes for means and
centred products, even on a redraw that only advances [picture fade](../../frontend/web/xy.js#L302).
At 100,000 frames the converted arrays alone allocate $2\times8\times100\,000=1\,600\,000$ bytes per draw.

Keep the converted values, sample extrema and unformatted statistics for the latest trace, selected pair and
calibration factors. Recompute the axes from those extrema when the scale settings change. Reformat when
the units change. Preserve the two-pass centred calculation for small signals on large
offsets, omit statistics for min/max pairs and keep fade, Hold, stale text and picture sequence checks live.
X–Y points need acquisition order. Reducing them by horizontal column as for a spectrum can join unrelated
parts of a loop.

## 6. Update a cursor without repainting the trace

The [main pointer handler](../../frontend/web/app.js#L4747) requests a draw even for movement in a margin
with no active cursor. The [2D crosshair](../../frontend/web/app.js#L4212) lives on the trace canvas.
Removing the previous lines currently requires restoring the underlying picture. The cursor text already has
its own DOM element. [writeReadout](../../frontend/web/app.js#L4273) replaces its HTML then reads
`scrollHeight`, which can force layout.

1. Skip moves that leave the cursor absent and requests that only repeat a cleared readout. Compare the new
   text with the last text before replacing child elements. Still recheck wrapping when the available width,
   font metrics or unit placement change. Preserve the rule that the strip only grows until the pointer leaves.
2. If necessary, try two thin, clipped, pointer-transparent dashed lines above the canvas. Schedule the latest
   cursor position with the displayed plot. Keep the frame and coordinate map from the same draw, so a newer
   pending frame cannot supply values for an older trace. Preserve the zoom window's frequency notification,
   trigger dragging, zoom rectangle, pointer leave and theme changes.
3. Promote to a full redraw on wrap, resize, changed axes or new data. When a new live trace already needs
   every frame, a separate cursor may save little. Measure that case alongside Hold. Check fractional DPR,
   clipping and dash alignment in the tiled and untiled paths before adopting a separate element.

## 7. Other opportunities and limits

- [Lock-in strip](../../frontend/web/lockin.js#L2119). `histFirstAt` already narrows the time range by
  binary search. `stripReduce` reuses its output buffer and retains extrema in time order. It still walks
  the visible frames separately for each line. The largest history and eight demodulators showing both X
  and Y permit $100\,000\times16=1\,600\,000$ frame-line visits. Consider calculating the column and time
  gap once per visible frame for all lines, using reusable storage. Keep non-finite breaks and phase jumps
  per line, preserve the first and last points of every piece and test a wrapped ring and Hold. A single
  line may cost more with this extra pass. Compare before adopting.
- [Meters trend](../../frontend/web/meters.js#L1571) already checks time-column movement, and
  [traceStrokes](../../frontend/web/meters.js#L1609) bounds the scan, reuses storage and excludes outside
  neighbours from Auto. Its extra pass when margins change corrects the column positions. Keep that as a
  control when evaluating other plots.
- [Plot.resize](../../frontend/web/plot.js#L232) and [Lock-in resize](../../frontend/web/lockin.js#L190)
  assign both backing dimensions unconditionally. Guard each assignment when its rounded dimension is
  unchanged. Retain updates to CSS geometry, transforms, backdrop, tile placement and any required immediate
  redraw. Changing just the canvas position can move tiles. Check repeated translucent edges against a fresh
  repaint. This is primarily a resize improvement.

## How to decide which changes to keep

Make one change at a time against the same revision and replay the same inputs. First compare geometry and
readings. Then count work and time it without the diagnostic counters. These are proposed checks.

| Scenario | Counter or comparison | Existing starting point |
| --- | --- | --- |
| Spectrum at 8,192 and 524,288 FFT points, 1 and 8 rows, linear and log, narrow and full views | Bin visits, column evaluations, path vertices and exact move/line order. Include a narrow peak, exact edge, signed zero crossing, a gap inside a column and a changed frame of the same size. | [Page logic](../../frontend/checks/page_logic_check.js), [generator](../../frontend/checks/generator_page_check.js) |
| Octave display and Band power | Count integrations with fixed and Auto Top. Compare a band-edge tone, fractional overlap, density, changed bandwidth and a zoom hiding the largest peak. | [Page logic](../../frontend/checks/page_logic_check.js) |
| FRA with smoothing on and off, two grids, partial results, reference and fit | Smoother calls per hover, cursor indices, gaps at invalid data, phase wrap crossings, time-plot draws and timing of replies | [FRA page](../../frontend/checks/fra_page_check.js), [FRA math](../../frontend/checks/fra_math_check.js) |
| Scope Auto, dots, pairs and zoom, X–Y open and closed | Grid builds, bytes allocated, sample and reconstructed coordinates, RMS and correlation before and after a fade | [Scope reconstruction](../../frontend/checks/page_logic_check.js#L1465), [persistence](../../frontend/checks/persistence_render_check.py) |
| Pointer motion on live and held traces, capped and uncapped, light and dark, resize at DPR 1, 1.5 and 2 | Actual draws, layout work, time to a visible cursor, pixel differences at edges and wrapped readouts | [Display](../../frontend/checks/display_check.js), [readouts](../../frontend/checks/plot_readouts_render_check.py), [kept margins](../../frontend/checks/kept_margins_render_check.py), [tiles](../../frontend/checks/plot_tiles_render_check.py) |
| Long and short histories with one or many lines | Frames visited, path order, extrema, gaps, Auto bounds and retained memory | [Lock-in](../../frontend/checks/lockin_units_check.js), [Meters](../../frontend/checks/meters_page_check.js) |

Report cold setup, steady new frames and repeated draws of a held frame separately. Record median and 95th
percentile frame time, allocation and retained memory, and whole-browser CPU on both software and accelerated
Canvas 2D. Keep the same incoming rate, viewport, DPR and redraw cap. Check how many new results actually
reached the screen. A faster loop that drops additional updates, changes a peak or delays cursor feedback
would fail the comparison.
