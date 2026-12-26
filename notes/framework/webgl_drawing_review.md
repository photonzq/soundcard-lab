# WebGL drawing in the spectrogram and 3D waterfall

Static review of the drawing code at `6c52921b`, including the changes in
[framework plan](framework_plan.md) §156.17. All counts below come from array dimensions, loops and draw calls.
No browser, instrument, timing run or GPU trace was used for the review itself. Each finding's verdict and status
follow in the next section, and the measured effect of the adopted changes near the end; both come from the code
at `93a29f59` and a headless Edge. The four correctness cases are fixed in the commits their statuses name, each
with its case in the render checks.

**Keep the rings of uncalibrated levels.** They let the user recolour a full history or
turn the camera without repeating the frequency reduction. The clearest remaining saving is in **linear Auto** on
the main page. A pointer move can trigger a scan of every retained FFT bin. One maximum per source row would
give the same scale while limiting the redraw scan to at most 4096 values. **Status: adopted** in `821b364b`
(finding 5 below).

## Every finding was checked against the code

Each finding was checked against the code before anything changed, so that every change rests on a cost or a fault
that the code confirms, and the costs were then measured in a headless Edge (the section
[The adopted changes save the scan and the rebuilds](#the-adopted-changes-save-the-scan-and-the-rebuilds)). The
sections below repeat each finding's status where they describe it. Fixed means the fault removed in the commit
named, with a check in the render checks; adopted means built as the review proposes, in the commit named; deferred
means left for a later decision, for the reason its section gives.

| # | Finding | Section | Verdict | Status |
| --- | --- | --- | --- | --- |
| 1 | `PICTURE_FS` converts the colour index to an integer before the clamp | Correctness case 1 | Confirmed in the code; Direct3D 11 and the software renderer saturate the conversion, so the colour is right on both | Fixed, `e7e758fe` |
| 2 | A retired tile's context loss selects 2D for its replacement | Correctness case 2 | Confirmed in a browser, on the main page and in the 3D window | Fixed, `9e38c336` |
| 3 | The first frame after a switch to 2D inside `sgPrepare` goes to the retired recorder | Correctness case 3 | Confirmed in a browser; one frame | Fixed, `2e872cd2` |
| 4 | `glAdd` leaves the key valid after a skipped push | Correctness case 4 | Confirmed in a browser | Fixed, `451884a5` |
| 5 | Linear Auto scans every kept level at each draw, and a new high forces a rebuild of every row | Optimisation 1 | Confirmed and measured | Adopted, `821b364b` |
| 6 | The levels' key holds the plot's placement, so a change of the time axis alone rebuilds every row | Optimisation 2 | Confirmed and measured | Adopted, `544e98bc` |
| 7 | The rebuild makes an array of the whole ring beside the texture's store | Optimisation 2 | Confirmed | Adopted, `544e98bc` |
| 8 | The waterfall's one-second timer draws a frame every second | Optimisation 3 | Confirmed and measured | Adopted, `93a29f59` |
| 9 | A pointer move redraws the whole spectrogram for the crosshair | Optimisation 3 | Confirmed in the code | Deferred |
| 10 | The perspective grid builds its ticks twice and sends its buffer at every frame | Optimisation 3 | Confirmed in the code | Deferred |
| 11 | Oblique positions outside the tile could be culled | Optimisation 3 | Not measured | Deferred |
| 12 | The break flag could be an instance attribute | Optimisation 3 | Not measured | Deferred |
| 13 | `forwardWaterfall` copies the rows that the main page has already copied | Optimisation 4 | Confirmed in the code | Deferred |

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

These cases were identified by inspection and then run in a headless Edge. Each is fixed, and the spectrogram's and
the waterfall's render checks ([sgram_gl_render_check.py](../../frontend/checks/sgram_gl_render_check.py),
[wf_gl_render_check.py](../../frontend/checks/wf_gl_render_check.py)) hold it; each case's status gives the fix,
its check and what the check showed on the code before the fix.

1. **Extreme linear colour scales can exceed the integer range.** `PICTURE_FS` converts the rounded index to
   an integer before clamping it. `linSteps` permits a Top of 10⁻⁹ FS. At 0 dBFS with zero offset the index
   is `255 / (√2 × 10⁻⁹) ≈ 1.80 × 10¹¹`, beyond a signed 32-bit integer. The subsequent clamp cannot guarantee
   saturation at 255. Clamp the floating index before conversion. Compare with `sgPaintRow` at zero, half
   steps, Top and extreme overload.

   **Status: fixed** in `e7e758fe`. `PICTURE_FS` ([sgramgl.js](../../frontend/web/sgramgl.js)) clamps the floating
   index before the conversion, `int(clamp(floor(idx + 0.5), 0.0, 255.0))`, where the review found
   `clamp(int(floor(idx + 0.5)), 0, 255)`. The GLSL ES 3.00 specification defines the conversion of a float to an
   `int` only as dropping the fractional part and gives no result for a value beyond the range of `int`
   ([The OpenGL ES Shading Language 3.00, revision 6, Section 5.4.1, p. 61](https://registry.khronos.org/OpenGL/specs/es/3.0/GLSL_ES_Specification_3.00.pdf)),
   so that a clamp after the conversion cannot be relied on. The index exceeds $2^{31}-1$ when
   $255\,A_\mathrm{ref}\,10^{L/20}/A_\mathrm{top} > 2^{31}-1$, with $L$ the level in dBFS with its offset,
   $A_\mathrm{ref}$ the amplitude of 0 dBFS in the axis's unit ($1/\sqrt{2}$ in FS rms) and $A_\mathrm{top}$ the
   linear Top. At $L = 0$ dBFS in FS rms this needs
   $A_\mathrm{top} < 255/(\sqrt{2} \times 2\,147\,483\,647) = 8.40 \times 10^{-8}$ FS, and at the smallest Top,
   $10^{-9}$ FS, every level above $20\log_{10}(2\,147\,483\,647 \times 10^{-9} \times \sqrt{2}/255) = -38.5$ dBFS
   exceeds it. In a headless Edge whose WebGL runs on Direct3D 11 through ANGLE, with Top at $10^{-9}$ FS and every
   kept row a tone of 0 dBFS, all the pixels along a line across the picture showed the palette's last entry, the
   frequency grid's lines apart ([correctness_probe.py](scripts_archive/webgl_review/correctness_probe.py)): that
   back end saturates the conversion, and other back ends need not. The clamp before the conversion removes the
   dependence. The spectrogram's render check holds the case on the graphics processor and with the software
   renderer (`--disable-gpu`): with every kept row a tone of 0 dBFS at bin 500 over a floor of −120 dBFS and Top at
   $10^{-9}$ FS, 99.9 % of the picture's pixels take the palette's last colour and none its first. The software
   renderer saturates the conversion as well, so that the check passed on the code before the fix too; it guards a
   back end that does not.

2. **A retired tile can report context loss after a mode change.** `area.dispose` asks `WEBGL_lose_context`
   to lose the old context. Its listener still calls `sgGlLost` or `glFail`. A late event can mark the
   replacement failed. Ignore loss from disposed tiles or check the current area identity. Switch between
   Automatic and WebGL, deliver an old loss event, then lose the active context. Only the latter should
   select 2D.

   **Status: fixed** in `9e38c336`. The fault was confirmed in a headless Edge
   ([correctness_probe.py](scripts_archive/webgl_review/correctness_probe.py)): with the spectrogram drawn by WebGL
   under Automatic, switching the display setting to WebGL drew with WebGL at once and in 2D, with `sgGl.failed`
   set, ten frames and 300 ms later; switching back to Automatic drew with WebGL again. `dispose()` calls
   `loseContext()`, the browser fires `webglcontextlost` at the retired canvas in a later task, and the listener
   that `SgramGl.area` added to that canvas called the page's `lost` callback whether or not the area was still in
   use: `sgGlLost` on the main page, `glFail` in the waterfall window, whose renderer switch works the same way. A
   switch between Automatic and WebGL therefore ended in 2D until the next change of a display setting. The fix
   ignores the event in a disposed area: `SgramGl.area` keeps a flag that `dispose()` sets before it loses the
   context, and the listener calls the page's `lost` callback only while the flag is clear. Both render checks hold
   the case, the spectrogram's with a switch from Automatic to WebGL and back, the waterfall's with one from WebGL to
   Automatic, each renderer read 300 ms after its switch; on the code before the fix both found 2D, with
   `sgGl.failed` set on the main page, and with the fix WebGL draws after every switch (`gl-any`, then `gl-gpu`).

3. **The first fallback frame can use the discarded recorder.** `drawSpectrogram` saves `P.ctx` and the inner
   rectangle before `sgPrepare`. If the texture exceeds the dimension limit, `sgGlApply` replaces the tiles
   synchronously. The first 2D blit can reach the old recorder whose `drawImage` does nothing. A scheduled
   redraw can mask this. Choose the renderer before beginning the frame or restart the draw after replacement.
   Force a small limit with held data and inspect the first fallback frame.

   **Status: fixed** in `2e872cd2`. `drawSpectrogram` ([app.js](../../frontend/web/app.js)) takes `c = P.ctx` and the
   inner rectangle before it calls `sgPrepare`, which replaces the tiles at once (`sgGlApply`, then `Plot.useGl`)
   when `gl.fits(F, sg.cap)` fails, so that the 2D blit went to the retired recorder, whose `drawImage` does nothing.
   The redraw that `sgGlApply` requests comes at the next animation frame, since the scheduler keeps requests made
   during a draw for the next frame ([display.js](../../frontend/web/display.js), `scheduler`), so one frame showed
   no picture. It takes a picture wider, or a history longer, than the largest texture the graphics processor allows.
   The fix draws again when `sgPrepare` has changed the renderer, `if (P.ctx !== c) return drawSpectrogram();` after
   the call; the second draw's `sgPrepare` finds the key that the first one's left after the switch, so that no row
   is reduced twice. The spectrogram's render check holds the case: with WebGL drawing the steady rows, the area's
   `fits()` made false and the key cleared, one call of `drawSpectrogram`, and the picture read back from the plot
   area's context before any frame. On the code before the fix the picture held 3 colours, the backdrop and the
   grid's lines, the colour bar's being the only `drawImage` of a 2D context in the draw
   ([case3_probe.py](scripts_archive/webgl_review/case3_probe.py)); with the fix it holds 396, the steady rows'
   slope. One run on the code before the fix passed, with 491 colours: the code allows that only if the draw began
   with `sgGl.mode` null, as a context loss leaves it until `sgGlApply` runs in a task of its own, so that the draw
   went over to 2D before it took its context. The check therefore requires the draw to begin with WebGL's recorder
   as the plot area's context, and chooses WebGL from 2D before it, a switch that retires no WebGL area.

   The 3D waterfall window meets a ring larger than WebGL's textures in `glFill`, which calls `glFail`: the switch to
   2D comes in the next task, and the draw that found the ring too large returns without slices, so that one frame
   shows the plot area empty before the 2D drawing follows ([waterfall.js](../../frontend/web/waterfall.js),
   `drawGl`). It takes more columns or kept slices than the context's `MAX_TEXTURE_SIZE`. Starting the draw again in
   2D at once, as the main page does, would remove that frame; it is open for the user's decision.

4. **A skipped waterfall update can survive a change back to the old settings.** `glAdd` skips pushes on a
   key mismatch but leaves the old key valid. If a row arrives under setting B and the controls return to
   A before `glFill`, its early return can leave the GPU ring behind `slices`. Invalidate the key on a skipped
   addition or compare a stream revision too. Change the frequency axis twice around one batch without a draw,
   then compare the newest level and flag with the CPU slice.

   **Status: fixed** in `451884a5`. `glAdd` ([waterfall.js](../../frontend/web/waterfall.js)) returned without a push
   when the rows' key differed from `glState.key` and left that key as it was, so that a return to the old settings
   before the next draw found it equal in `glFill`, which kept the ring without the rows skipped. It takes two changes
   of the setting within one frame interval, which a low frame-rate limit lengthens. The fix clears `glState.key`
   when `glAdd` skips a push, as `addSlices` clears it for the rows that come while the window is hidden
   ([framework plan](framework_plan.md) §156.18), so that the next draw fills the ring again. The waterfall's render
   check holds the case: with the window drawing by WebGL, the frequency axis switched without a frame, a batch of
   rows handed at once to the window's own handling of its message (`takeRows`), and the axis switched back before
   the next draw. On the code before the fix the key stood after the skipped batch, the next draw made no ring and
   pushed nothing, and the ring lacked the newest slice; with the fix the key is cleared, the next draw makes the
   ring once, and its last push holds the newest slice's 613 levels and its break flag, equal to that slice reduced
   apart.

## Optimisation priorities

The ranking reflects how much repeated work can be removed and how easy it is to preserve the picture.
The effect of the adopted changes on frame time is measured near the end of the note.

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

**Status: adopted** in `821b364b`. `sgAddRows` keeps each row's largest level in `sg.rowMax`, in the row's slot, as the
row arrives; `sgPrepare` takes the largest of the valid slots' maxima at every draw, at most 4096 values, and forms
Auto's top from it as this section describes: the offset and reference applied, the −299 dBFS guard, the 1–2–5
rounding and `linAutoTop`'s hysteresis. An overwritten peak leaves the scale, and tied peaks stay. The maxima are
kept in every mode rather than built on entering Auto: their upkeep is $B$ comparisons a row, 1025 at a 2048-point
FFT or about $10^5$ a second at 100 rows a second, and a lazy build would need its own invalidation at every reset
of the ring. A new high leaves `sg.key` alone in `sgAddRows`: the key holds Auto's top, which `sgPrepare` recomputes
at every draw, so the next batch is written as it arrives, and the draw then changes the scale's uniforms with WebGL
or repaints the image in 2D. Figure 1 gives the redraw and a new high before and after the change.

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

**Status: adopted** in `544e98bc`, both parts. The levels' key holds the frequency columns alone: $F$, $f_0$ and $f_w$
(`sg.f0`, `sg.fw`) with the axis type and limits, the input rate, the bin count and spacing and the capacity. The
drawing key need not hold the placement either: `picture` takes the inner rectangle at every draw, and the 2D image
of $F$ by $C$ pixels is blitted into it with a transform made at every draw, so neither keeps anything of the
placement between draws; the orientation, which enters only that drawing (`classic` in `picture`, the transform in
2D), leaves the key with it. A change of the time axis alone therefore keeps every row's reduction, in WebGL
(`glColKey`) and in 2D (`sg.key`), while a stale mirror or a new context still rebuilds. The rebuild reduces each
kept row straight into its slot of the texture's store (`rowTarget`), sent at the flush in a run or two of slots, so
that the array of the whole ring is not made: 30 MiB less during a rebuild at this section's $F = 1920$, $C = 4096$.
`sgReduce` writes all $F$ columns of a slot, so a rebuilt slot keeps nothing of its old levels. The slots past
`count` keep the levels the store held, since `alloc` at an unchanged size keeps the store as it was; the shader
reads no slot past `count`, so they never show, and anything that comes to read the whole ring needs `alloc` to
clear the store first.

### 3. Skip unchanged work on the waterfall page

- The one-second timer calls `requestDraw("wf")` whenever `src` exists, even after the stopped repaint and
  the stale transition. Keep the opener handshake, the final repaint and changes to held or stale status.
  Skip subsequent identical frames. On the main page, a cursor-only update could reposition the two DOM
  lines and update the readout separately, provided pin marks, optional slices and pending data still redraw.

  **Status:** the timer **adopted** in `93a29f59`. It asks for a frame only for the repaint once the slices have
  stopped and when the stale mark's state differs from the one the last frame drew (`staleShown()` against
  `staleDrawn`); a new row's frame takes the mark away, and the hello goes out every second as the opener's
  handshake. An idle window draws no frame. The cursor-only update on the main page **deferred**: with Auto's scan
  gone a redraw takes 0.8 ms with WebGL and 2.0 ms in 2D (Figure 1), which leaves a separate path little to save,
  and that path would need its own care for pins, slices and pending rows.

- `perspectiveSegments` and `perspectiveLabels` independently build `perspectiveTicks`. Share one result.
  Each world-space grid segment currently expands to `6 × 12 × 4 = 288` bytes and `render` resends the buffer
  each frame. Cache it across new slices when ticks, box height, theme and selected edges are unchanged.
  Reproject labels on camera changes and read the canvas offsets once before writing label styles.

  **Status: deferred.** Both points hold in the code: `perspectiveSegments` and `perspectiveLabels` each call
  `perspectiveTicks`, and `render` sends the grid's segments with `bufferData` at every frame. The grid is small
  beside the slices' 2,400,000 vertices of a frame at $M = 2000$, $P = 200$, and an idle window draws no frames, so
  the grid is drawn only with new slices or a turn of the camera.

- Keep `spill` for history retention. For oblique draws, cull only positions whose highest possible peak and
  widest stroke lie entirely outside the tile. `Wf3d.shown` is a useful starting bound for the drop report.
  Include the shader's extended joins and the snapped frame edges before using a bound for drawing.

  **Status: deferred.** A bound that misses the strokes' extended joins or the frame's snapped edges would drop
  slices that still show, and the saving applies only to oblique views whose front lies past the frame.

- Consider an instanced break attribute only after measuring the vertex cost. The flag is constant across a
  slice, but moving it out of the texture requires keeping instance order aligned with the wrapped ring and
  the Z offset. Repeated reads of one texel may already be cheap.

  **Status: deferred**, as the bullet advises: no measurement shows the flag's reads to cost time.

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

**Status: deferred.** The copy that `forwardWaterfall` makes while the window is open moves $4B$ bytes of levels and
one flag byte a row. At $f_s$ samples a second, a hop of $H = N(1-o)$ samples and $B = N/2+1$ bins, with the
row-rate limit not reached, that is $(f_s/H)\,4B = 4f_s(N/2+1)/(N(1-o)) \approx 2f_s/(1-o)$ bytes a second:
$2 \times 48\,000/0.25 = 384\,000$ bytes a second at 48 kHz and 75 % overlap, whatever $N$, a copy of well under a
millisecond a second. A single transfer of the message's buffer would save it at the price of tracking every reader
of that buffer. The memory at the largest FFT lengths is the separate decision this section names.

## The adopted changes save the scan and the rebuilds

The counts above give the work each change removes; a running page shows what that work costs in a draw and in
processor time. [webgl_review_bench.py](scripts_archive/webgl_review/webgl_review_bench.py) serves two copies of
`frontend/web` statically, one with `app.js` and `waterfall.js` before the changes and one after, to a headless Edge
at 1400 by 900 CSS px and a pixel ratio of 1, with the graphics processor (WebGL on Direct3D 11) and with
`--disable-gpu` (2D). The main page's spectrogram holds 60 s of history, 4096 rows of 1025 bins (a 2048-point FFT at
48 kHz, a row every 512 samples), in linear Auto, filled with made-up rows. The script times a redraw with no new row
(30 times), a new high followed by an ordinary message and the draw (7 times), the time axis alone (7 times) and, as
a control, the whole rebuild (7 times). For the time axis alone it minimizes the scope's panel, so that the
spectrogram's picture grows from 192 to 313 px high at a width held at 897 px; a height set on the canvas itself
does not do, since the panel's flex layout sets the canvas's height
([resize_probe.py](scripts_archive/webgl_review/resize_probe.py)). It then streams 30 messages a second, 93.75 rows
a second, for 10 s while it reads the processor time of Edge's renderer and graphics processes, and last leaves the
3D waterfall window idle for 10 s after its stale mark has come. Before and after alternate over two rounds in each
mode, so that a drift of the computer's speed falls on both; the whole computer's load, Edge included, lay between
15 % and 36 % of its eight logical processors in the measured windows. The table gives the medians of both rounds'
samples.

| Step | WebGL, before | WebGL, after | 2D, before | 2D, after |
| --- | ---: | ---: | ---: | ---: |
| Redraw with no new row, ms (60 samples) | 7.5 | 0.8 | 6.9 | 2.0 |
| New high, an ordinary message and the draw, ms (14) | 44.3 | 1.3 | 156.2 | 138.2 |
| Time axis alone, 192 to 313 px, ms (14) | 42.7 | 1.5 | 144.9 | 2.6 |
| Whole rebuild, the control, ms (14) | 41.3 | 37.3 | 148.6 | 139.9 |
| Stream, renderer and graphics processes, % of one core (each round) | 59.2, 46.0 | 28.1, 29.1 | 54.3, 43.0 | 30.2, 29.5 |
| Idle waterfall, frames a second | 1.0 | 0 | 1.0 | 0 |
| Idle waterfall, renderer and graphics processes, % of one core (each round) | 0.8, 0.3 | 0.3, 0.3 | 2.0, 1.4 | 0.6, 0.5 |

![Figure 1](figures/webgl_review_times.png)

*Figure 1. The spectrogram's draws before and after the changes, median times on a logarithmic axis, with WebGL on
the graphics processor and in 2D (`--disable-gpu`), for 4096 rows of 1025 bins in linear Auto: a redraw with no new
row, a new high, the time axis alone (192 to 313 px) and the whole rebuild as the control. Data:
`scripts_archive/webgl_review/webgl_review_bench.py`; drawing: `scripts_archive/webgl_review/fig_webgl_review_bench.py`.*

With WebGL the redraw takes 0.8 ms after the change against 7.5 ms before it (Figure 1). The difference is Auto's
scan of the kept levels, $t_\mathrm{scan} = 7.5 - 0.8 = 6.7$ ms, or $6.7\ \mathrm{ms}/(4096 \times 1025) = 1.6$ ns a
level. At the stream's $r = 30$ draws a second it comes to $r\,t_\mathrm{scan} = 30 \times 6.7\ \mathrm{ms} = 0.20$ s
a second, a fifth of a core: most of the 24 points by which the stream's renderer and graphics processes fall with
WebGL, from a mean of 52.6 % of a core to 28.6 % (Figure 2). In 2D the scan comes to
$30 \times (6.9 - 2.0)\ \mathrm{ms} = 0.15$ s a second, most of the 19 points, from 48.7 % to 29.9 %.

A new high cost 44.3 ms with WebGL before the change, about the control's 41.3 ms: the next batch found the key
cleared, and the draw reduced and sent every row again. After it, the draw changes the scale's uniforms alone, 1.3
ms. In 2D the colours are painted into the image, so a new high repaints every row, 138 to 156 ms before and after
alike; `linAutoTop`'s hysteresis keeps such repaints rare, since the top moves only when a peak passes its 1–2–5
step or the values fall below a third of it. The time axis alone cost the whole rebuild while the key held the plot's
placement, 42.7 ms with WebGL and 144.9 ms in 2D; keyed by the frequency columns it costs a redraw, 1.5 and 2.6 ms.
The whole rebuild keeps its time: 41.3 ms with WebGL before the change, the 6.7 ms scan included, against 37.3 ms
after it. The reduction of $4096 \times 1025$ levels and the upload set it, and leaving out the array of the whole
ring, $4 \times 897 \times 4096 = 14\,696\,448$ bytes here, saves memory rather than time.

![Figure 2](figures/webgl_review_stream.png)

*Figure 2. The processor time of Edge's renderer and graphics processes while 30 messages a second, 93.75 rows, stream
into the spectrogram, before and after the changes, with WebGL and in 2D: bars the mean of two 10 s rounds, dots each
round. Data: `scripts_archive/webgl_review/webgl_review_bench.py`; drawing:
`scripts_archive/webgl_review/fig_webgl_review_bench.py`.*

The idle waterfall window drew one frame a second before its change and none after it. With WebGL a frame of its 60
slices cost little: 0.3 % to 0.8 % of a core against 0.3 % with no frame drawn. In 2D the window took 1.4 % to 2.0 %
against 0.5 % to 0.6 %.

## Checks for a later implementation

Use the existing [page logic](../../frontend/checks/page_logic_check.js) and
[waterfall logic](../../frontend/checks/waterfall_page_check.js) checks for history, wrap, grouping and
scale transitions. Extend the [spectrogram](../../frontend/checks/sgram_gl_render_check.py),
[waterfall](../../frontend/checks/wf_gl_render_check.py) and [tile](../../frontend/checks/plot_tiles_render_check.py)
render checks with the cases above. Include partial histories, fractional display densities, both time
orientations, a peak leaving the ring, a break across a batch boundary, Z offsets and camera turns through
the back of the box. Compare colours against the intended time reduction for each renderer.

**Status:** the page logic check holds the adopted changes' cases: each row's maximum kept with its slot, Auto's top
from the largest of them, a new high leaving the key until the draw, a peak leaving the ring as its rows are
overwritten, and the key kept under a change of the time axis alone. The waterfall logic check holds the timer's: no
frame with the stale mark drawn already, one when the mark comes, none at the next second. Both pass at `93a29f59`, as do
the spectrogram, waterfall and tile render checks, run unchanged. The spectrogram's and the waterfall's render checks
hold the four correctness cases, each case's status giving its check; at `451884a5` the 32 page checks in Node and the
spectrogram (24 checks), waterfall WebGL (40) and waterfall (22) render checks pass. The render checks' cases for
the review's other findings are open.
