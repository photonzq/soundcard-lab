# WebGL drawing in the spectrogram and 3D waterfall

Static review of the drawing code at `6c52921b`, including the changes in
[framework plan](framework_plan.md) §156.17. All counts below come from array dimensions, loops and draw calls.
No browser, instrument, timing run or GPU trace was used.

**Keep the rings of uncalibrated levels.** They let the user recolour a full history or
turn the camera without repeating the frequency reduction. The clearest remaining saving is in **linear Auto** on
the main page. A pointer move can trigger a scan of every retained FFT bin. One maximum per source row would
give the same scale while limiting the redraw scan to at most 4096 values.

## From a measurement to a frame

1. [processing.cpp](../../gateway/src/processing.cpp) builds the rows in `sgram_setup` and `sgram_segment_done`.
   For FFT length `N`, sample rate `fs` and overlap `o`, the hop is `H = round_half_even(N (1 − o))`.
   Each transform contributes `B = N/2 + 1` bins. The gateway subtracts the mean, windows the segment, divides
   squared FFT magnitudes by the squared window sum and doubles the interior bins. DC and Nyquist keep their
   single contribution. To limit the row rate to `r`, it combines `q = max(1, ceil(fs / (H r)))` segments.
   The mean or maximum is taken per bin in linear power. The stored level is
   `10 log10(max(power, 0.5 × 10⁻³⁰) / 0.5)` dBFS and the row interval is `dt = q H / fs`.
2. [main_page.cpp](../../gateway/src/main_page.cpp) sends `KIND_SPECTROGRAM` with a 56-byte header, one
   flag byte per row, padding to a four-byte boundary and float32 rows, oldest first.
   [app.js](../../frontend/web/app.js) calls `sgAddRows`, `forwardWaterfall` if the window is open, and
   `requestDraw("spectrogram")`. The waterfall receives rows from its opener. Both views measure age from
   the newest retained data in regular steps. A break is marked without inserting blank rows for elapsed wall time.
3. [display.js](../../frontend/web/display.js) coalesces dirty plots into animation frames with an optional
   rate limit. Several messages can arrive between frames. A lower drawing rate still lets each message update
   the history. A hidden spectrogram can accumulate raw rows with its display copy marked stale.
4. [plot.js](../../frontend/web/plot.js) supplies the layout. `Plot.useGl` replaces the drawing tiles, keeping
   the original canvas for layout and pointer events. `inner()` and `layoutTiles()` agree on the inset, snapped
   frame edges. The centre tile uses the selected drawing density. Four Canvas 2D margins stay at screen density.
   `marginRecorder` compares commands at the end of the task and repaints only changed records. It retains object
   references, so `drawColourBar` supplies a fresh canvas when its contents change.

The two windows select renderers independently. Automatic sets `failIfMajorPerformanceCaveat` and leaves the
decision to the browser. Explicit WebGL allows a software implementation. The probe checks the maximum texture
dimension. It cannot establish how much memory a particular allocation will have. Canvas 2D is the fallback.

### What the shared drawing context records

[SgramGl.area](../../frontend/web/sgramgl.js) implements the subset of Canvas calls these plots use.
`Plot.begin` paints the background. Rectangles and stroked paths, including dash pieces, become triangles in
CSS coordinates. Each vertex stores two coordinates and four colour components. The recorder merges adjacent
solid runs, preserving the position of a `picture` or `custom` operation between runs. This keeps a floor under
the slices and a grid or pin above a spectrogram.

`flush` sends the pending spectrogram rows, uploads the used portion of the shared vertex buffer once when
needed, then draws the operations in order. The solid and picture programs reuse vertex array objects and
cache uniform values by location. The waterfall uploads its own rows inside its custom draw. Its context
requests depth and antialiasing. The recorder restores the viewport, depth mask and test, polygon offset and
blend state afterwards. Text uses an overlay canvas when needed. The spectrogram crosshair uses two page
elements and the waterfall reuses spans for labels over the plot.

## How a spectrogram pixel gets its colour

`sgReset` reserves `C = max(16, min(4096, ceil(history / dt), floor(64 MiB / (4 B))))` rows.
`head` is the next write and `count` the number of valid rows. Changing the bin count, spacing, channel,
row interval or history length resets the ring. In WebGL the same slots have three representations.

| Representation | Shape | Purpose |
| --- | --- | --- |
| `sg.rows` with separate flags | `B × C` floats | Source bins for readouts, slices and changes of frequency axis |
| `SgramGl.area` mirror | `F × C` floats | CPU copy reduced to the frequency extent of the inner tile in device pixels |
| `levels` texture | `F × C` R32F texels | The shader reads the same physical row numbers directly |

### Frequency reduction

`sgColumns` converts the edges of each column to frequencies `fa` and `fb`, including the
frame inset. Bin `i` lies in the column when `fa ≤ i Δf < fb`. Dividing by `Δf` and taking integer bounds
gives `ceil(fa / Δf)` through `ceil(fb / Δf) − 1`. `sgReduce` takes the largest dBFS value in that range.
With no centre in the column it interpolates the two neighbouring dBFS values at the frequency of the pixel
centre. On a log axis this frequency is the geometric mean of the edges. This reduction preserves narrow
peaks when zoomed out. Each colour represents a level, with no integration of power across the pixel.

### Uploads

In steady operation `sgPaintRow` writes through `rowTarget(slot)` into the mirror. Each slot
enters the dirty list once. Sorting by physical slot lets `upload` send consecutive rows in one `texSubImage2D`.
For example, writes to slots 6, 7, 0 and 1 in a ring of eight take two transfers. Further writes before
the draw can wrap again. Each slot still contributes only its last value. `sgPrepare` rebuilds the reduced
history if its layout or bin mapping changes, or if writes were skipped. A palette change alone replaces
the 256-entry RGBA8 texture. A scale change alone updates uniforms.

### Time reduction

`PICTURE_FS` shades a rectangle of two triangles. It flips the WebGL vertical coordinate and uses
the tile origin and scale to recover CSS pixel edges. Age increases down from the top in Waterfall and left
from the right edge in Classic. The entire time axis spans `C dt`, even during initial fill. For a pixel
spanning ages `[a0, a1)` in row units, the row centre condition and integer bounds are

```text
a0 ≤ j + 0.5 < a1
a0 − 0.5 ≤ j < a1 − 0.5
ceil(a0 − 0.5) ≤ j < ceil(a1 − 0.5).
```

If the interval contains no centre, use `floor((a0 + a1) / 2)`. Then intersect with `[0, count)`. An empty
intersection gives the plot background. Age `j` maps to `(head − 1 − j + C) mod C`. The shader computes the
first slot once, steps backwards with wrap and takes the largest level. Its loop limit of 4096 must cover
`SGRAM_MAX_ROWS`. With a full ring compressed to fewer time pixels, the intervals partition the centres.
Interior work then scales roughly as `F C` level fetches per picture, even if only one new row was uploaded.
When the rows are magnified there is typically one fetch per covered pixel.

### Scale and cursor readout

Let `L = v + off` for the selected level `v` and the calibration and density offset.
The dB colour index is `255 (L − Bottom) / (Top − Bottom)`. Linear uses
`255 Aref 10^(L/20) / Atop`. Both target the nearest palette entry from 0 to 255. Canvas 2D paints the same
frequency reduction into a colour image and samples the nearest row in time. `sgCursor` reads one original
bin at the pointer's row. A brief tone can colour a compressed pixel even when the cursor reports a lower
level from another row in that pixel.

## How the waterfall draws depth

[waterfall.js](../../frontend/web/waterfall.js) keeps full spectra newest first. With **One slice every** set to `e`,
`takeRows` selects the last spectrum of each group of `e` rows and carries any break flag across the group,
including across messages. Slice spacing is `e dt`. A requested history already contains the selected rows.
Its sequence number guards against old replies. `sliceGen` changes when the window replaces the history.

[Wf3d.columns and levels](../../frontend/web/wf3d.js) apply the same peak or interpolation rule on the window's
own frequency axis. The oblique view uses the width of a slice, `M = Mw`, and perspective uses the plot width,
`M = W`. `glFill` replays retained spectra oldest first on a change of columns, capacity or history generation.
`glAdd` pushes matching live additions in that order. [Wf3dGl.renderer](../../frontend/web/wf3dgl.js) copies
each reduced row and its break flag into an `M + 1` wide R32F ring. This lets the next reduction reuse its
scratch array. The flag travels with the levels in each upload.

### Placement and visibility

Let `i0` be the first age in the selected Z range, `n` the number of selected positions and `P` the number
actually submitted. For instance `s`, the vertex shader sets `k = P − 1 − s` and reads age `i0 + k` from
`head − 1 − (i0 + k)` with one wrap. The first instance is the oldest submitted. The geometry uses `n`,
so the back stays fixed as the stack fills.

- **Oblique.** In device pixels of a `W × H` plot, `hs = max(1, round(Height × H))` for Height as a fraction.
  Set `steps = max(1, n − 1)` and `dy = max(1, floor((H − hs) / steps))`. The sideways step is
  `dx = min(round(dy tan(angle)), floor(W / (2 steps)))` for the available angles. This leaves
  `Mw = W − (n − 1) dx` columns. Position `k` starts at `x = (n − 1 − k) dx` with baseline
  `y = H − 1 − (n − 1 − k) dy`. Each older slice moves left and down. The front can extend past the
  frame while its peaks are still visible, so this view includes extra positions from `Wf3d.spill`.
  Clip depth `1 − 2 (k + 1) / (P + 1)` maps to window depth `1 − (k + 1) / (P + 1)`. Older slices win
  the less-than test.
- **Perspective.** Column `c` lies at `x = (c + 0.5) / M − 0.5` and a slice at `z = k / (n − 1) − 0.5`
  (`z = 0` for a single position). Normalised height times `boxH` gives `y`. The view and projection matrices
  determine visibility as the user rotates the box. A 35° vertical field and the aspect ratio set the horizontal
  field. At unit zoom the camera fits the bounding sphere in the narrower field. Projected labels and the
  shader use the same camera. Only the selected positions are drawn.

### Height, fills and strokes

`h01` returns zero for the missing-level sentinel or a level below the floor. Otherwise it clamps the dB
fraction `(L − Bottom) / (Top − Bottom)` or the linear amplitude fraction to [0, 1]. Dividing both terms of
the linear fraction by `Atop` gives the shader's expression, with `rel = Afrom / Atop`.

```text
(A − Afrom) / (Atop − Afrom)
    = (A / Atop − rel) / (1 − rel)
    = (10^((L − Top) / 20) − rel) / (1 − rel).
```

One instanced triangle strip per slice fills the area down to its baseline. The fragment shader mixes the
chosen colour with the background and writes opaque pixels. Even Lines mode fills with the background to
hide more distant curves. A break selects the marker colour for the line. The fill pass writes depth with
`polygonOffset(1, 64)` so a slice's own line remains visible. The slope term can matter in perspective.

The second instanced draw uses four vertices for each segment with a primitive restart index between
strips. Each vertex needs both endpoints to compute the stroke direction. In perspective the shader divides
by clip `w`, finds the normal in screen pixels and multiplies the offset by the endpoint's `w` on returning to
clip space. That maintains a constant projected width. Extending interior ends closes joins. The perspective
grid draws last with blending, a less-than-or-equal depth test and depth writes disabled.

For `M ≥ 2` and `P` valid instances the two slice draws have the following source-level counts.

| Per slice | Vertices | Level fetches | Break flag fetches |
| --- | ---: | ---: | ---: |
| Fill, including baseline and ends | `2 (M + 2)` | `M` | `2 (M + 2)` |
| Lines, two endpoints per vertex | `4 (M − 1)` | `8 (M − 1)` | `4 (M − 1)` |
| Total | `6 M` | `9 M − 8` | `6 M` |

At `M = 2000` and `P = 200`, this gives 2,400,000 vertices, 3,598,400 level fetches and 2,400,000 reads of
the per-slice flag per frame. These are counts in the shader source. Compiler decisions and texture caching
affect actual traffic. Fragment shading, multisampling, the palette and the grid are separate costs.

## Correctness cases to check before optimising

These cases were identified by inspection. Their visible effects still need to be checked.

1. **Extreme linear colour scales can exceed the integer range.** `PICTURE_FS` converts the rounded index to
   an integer before clamping it. `linSteps` permits a Top of 10⁻⁹ FS. At 0 dBFS with zero offset the index
   is `255 / (√2 × 10⁻⁹) ≈ 1.80 × 10¹¹`, beyond a signed 32-bit integer. The subsequent clamp cannot guarantee
   saturation at 255. Clamp the floating index before conversion. Compare with `sgPaintRow` at zero, half
   steps, Top and extreme overload.
2. **A retired tile can report context loss after a mode change.** `area.dispose` asks `WEBGL_lose_context`
   to lose the old context. Its listener still calls `sgGlLost` or `glFail`. A late event can mark the
   replacement failed. Ignore loss from disposed tiles or check the current area identity. Switch between
   Automatic and WebGL, deliver an old loss event, then lose the active context. Only the latter should
   select 2D.
3. **The first fallback frame can use the discarded recorder.** `drawSpectrogram` saves `P.ctx` and the inner
   rectangle before `sgPrepare`. If the texture exceeds the dimension limit, `sgGlApply` replaces the tiles
   synchronously. The first 2D blit can reach the old recorder whose `drawImage` does nothing. A scheduled
   redraw can mask this. Choose the renderer before beginning the frame or restart the draw after replacement.
   Force a small limit with held data and inspect the first fallback frame.
4. **A skipped waterfall update can survive a change back to the old settings.** `glAdd` skips pushes on a
   key mismatch but leaves the old key valid. If a row arrives under setting B and the controls return to
   A before `glFill`, its early return can leave the GPU ring behind `slices`. Invalidate the key on a skipped
   addition or compare a stream revision too. Change the frequency axis twice around one batch without a draw,
   then compare the newest level and flag with the CPU slice.

## Optimisation priorities

The ranking reflects how much repeated work can be removed and how easy it is to preserve the picture.
The relative effect on frame time remains open.

### 1. Cache one full-band maximum per source row

`sgPrepare` scans `count × B` bins in linear Auto **before** testing `sg.key`. This includes pointer redraws
with a held history. `sgAddRows` also scans an incoming batch to detect overflow. For a 48 kHz input, a
2048-point FFT, 75% overlap, 100 rows/s limit and 60 s requested history,

```text
H = 2048 × 0.25 = 512                q = ceil(48000 / (512 × 100)) = 1
B = 2048 / 2 + 1 = 1025              requested rows = ceil(60 × 48000 / 512) = 5625
C = min(4096, 5625, floor(67108864 / 4100)) = 4096
full history = 4096 × 1025 = 4,198,400 floats = 16,793,600 bytes
row maxima   = 4096 floats = 16,384 bytes
```

The maximum over all bins and rows equals the maximum of the row maxima. Store each maximum in the
corresponding physical slot when its source row arrives. Scan only valid slots so an overwritten peak expires
and tied peaks survive. Apply the offset and reference afterwards. Keep the `−299` dBFS guard, the 1–2–5
rounding and `linAutoTop` hysteresis down to one third of the previous Top. A maximum taken from the texture
would depend on the visible frequency range. To avoid extra work in fixed-scale modes, build the maxima
lazily on entering Auto and maintain them while active, including hidden updates.

Keep scale invalidation separate from level validity. Today a peak can clear `sg.key`. If another batch
arrives before the draw, `painted` becomes false, `glStale` is set and the whole ring is rebuilt. WebGL can
continue writing reduced levels while the scale is pending. Canvas 2D still needs to repaint its colours.

### 2. Reduce the cost of rebuilding the spectrogram

`glColKey` includes both dimensions through `place`. A time-axis-only resize can therefore reduce every
row again. Key the levels by the actual frequency mapping (`F`, `f0`, `fw`, axis type and limits, input
rate, bin count and spacing), capacity and source validity. Keep tile placement in the drawing key. A stale
mirror or new context still requires a rebuild.

`sgPrepare` currently creates `all`, reduces the valid slots into it and calls `rows(all)`, which copies it
into the mirror and sends the full allocation. At `F = 1920`, `C = 4096`, each array or R32F image has a
nominal payload of `4 × 1920 × 4096 = 30 MiB`. Temporary array, mirror and texture together account for
90 MiB of payload during a rebuild, in addition to the original bins. Reduce directly into the mirror,
supersede any pending writes and upload just the valid contiguous spans. The shader already guards unused
slots by `count`. Keep the existing batched path for ordinary arrivals.

### 3. Skip unchanged work on the waterfall page

- The one-second timer calls `requestDraw("wf")` whenever `src` exists, even after the stopped repaint and
  the stale transition. Keep the opener handshake, the final repaint and changes to held or stale status.
  Skip subsequent identical frames. On the main page, a cursor-only update could reposition the two DOM
  lines and update the readout separately, provided pin marks, optional slices and pending data still redraw.
- `perspectiveSegments` and `perspectiveLabels` independently build `perspectiveTicks`. Share one result.
  Each world-space grid segment currently expands to `6 × 12 × 4 = 288` bytes and `render` resends the buffer
  each frame. Cache it across new slices when ticks, box height, theme and selected edges are unchanged.
  Reproject labels on camera changes and read the canvas offsets once before writing label styles.
- Keep `spill` for history retention. For oblique draws, cull only positions whose highest possible peak and
  widest stroke lie entirely outside the tile. `Wf3d.shown` is a useful starting bound for the drop report.
  Include the shader's extended joins and the snapped frame edges before using a bound for drawing.
- Consider an instanced break attribute only after measuring the vertex cost. The flag is constant across a
  slice, but moving it out of the texture requires keeping instance order aligned with the wrapped ring and
  the Z offset. Repeated reads of one texel may already be cheap.

### 4. Avoid extra copies for large FFTs

`forwardWaterfall` slices both the flags and the level payload before transferring them. On the live path
`sgAddRows` has already copied the source rows. Two views of the original message could share a single
transfer of its buffer after the last main-page reader finishes. Verify that no reader uses a detached
buffer. Keep history replies separate and retain compact copies of selected slices so one slice cannot
pin an entire incoming batch.

The 64 MiB target applies to the main source ring alone. At the largest listed FFT length, 1,048,576,
the waterfall's 200 full-resolution spectra alone would occupy `200 × 524289 × 4` bytes, about 400 MiB
before any spill. Reducing retained data would affect frequency zoom and history. Treat that as a separate
design decision.

## Checks for a later implementation

Use the existing [page logic](../../frontend/checks/page_logic_check.js) and
[waterfall logic](../../frontend/checks/waterfall_page_check.js) checks for history, wrap, grouping and
scale transitions. Extend the [spectrogram](../../frontend/checks/sgram_gl_render_check.py),
[waterfall](../../frontend/checks/wf_gl_render_check.py) and [tile](../../frontend/checks/plot_tiles_render_check.py)
render checks with the cases above. Include partial histories, fractional display densities, both time
orientations, a peak leaving the ring, a break across a batch boundary, Z offsets and camera turns through
the back of the box. Compare colours against the intended time reduction for each renderer.
