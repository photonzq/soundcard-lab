# Building the Canvas 2D spectrogram colour table

**Keep the direct lookup in `sgPaintRow` and build the table in runs of equal colour.** The 65,536 possible
input codes map monotonically to just 256 palette indices. Finding the 255 transitions is enough to construct
the entire table. A palette change can reuse all the transitions.

The run-based builder is implemented in [app.js](../../frontend/web/app.js). It uses the inverse formulas
below with a correction at each transition, caches the linear constants and reuses both the packed table
and the six small palettes. The measurements in §162.7 of the [framework plan](framework_plan.md) at
`7678e6a5` cover the original packed table introduced in `a865db44`. The change in build time from the new
algorithm remains unmeasured.

## The original packed table and its cost

`sgLut()` converts one of the [six colour maps](../../frontend/web/colormaps.js) into 256 RGBA entries.
`sgColourTable(s, lut)` expands this 1 KiB palette into a 256 KiB array of packed colours. Each signed
16-bit level code $q$ represents $v=q\,\Delta$ dBFS with $\Delta=0.01$ dB. The word at index $q+32768$
holds R, G, B and 255 in memory order.

For each frequency column, `sgPaintRow` takes the largest code in the column or interpolates two adjacent
codes and rounds to the nearest code. The final colour operation is already just

```javascript
d[c] = t[q + 32768];
```

The new builder preserves that line, the frequency reduction and the 16-bit history. WebGL still reads
reduced levels from its texture and colours them in the shader.

In `a865db44` each rebuild allocated a fresh 65,536-word array, evaluated the scale and rounded and clamped
the index 65,536 times, then wrote 262,144 individual bytes. On the linear scale each iteration also called
`Math.pow`. The 2D branch of `sgPrepare` repeated this work even for changes confined to the frequency axis.

## Find the first code of each colour

Let $x(q)$ be the unrounded colour coordinate and let $I(q)$ be the palette index after rounding and
clipping to $[0,255]$. Both scale rules increase with $q$ over the available settings. The RGB components of
the palette may rise or fall arbitrarily. Only the ordering of the **indices** matters.

For $i=1,\ldots,255$, define $q_i$ as the first code with $I(q_i)\ge i$. JavaScript rounds a half-integer
towards positive infinity, so for these positive thresholds

$$
I(q)\ge i
\quad\Longleftrightarrow\quad
\operatorname{round}(x(q))\ge i
\quad\Longleftrightarrow\quad
x(q)\ge i-\tfrac12 .
$$

Compute the boundary in signed codes, then convert it to an array offset. With the last offset exclusive,

$$
e_0=0,\qquad
e_i=\min(65536,\max(0,q_i+32768)),\qquad
e_{256}=65536 .
$$

Palette entry $i$ fills offsets $[e_i,e_{i+1})$. Equal boundaries make an empty run. The two sentinels
cover both saturated tails even when the entire representable range maps to one colour. Store the offsets
in a `Uint32Array(257)` because the exclusive endpoint 65,536 exceeds the largest unsigned 16-bit value.

### dB scale

In the original dBFS reference, $T=\text{top}-\text{off}$ and $B=\text{bottom}-\text{off}$.
The available settings have $T>B$. Write $k=255/(T-B)$. The forward rule is $x(q)=(q\Delta-B)k$.
Solving for the first integer code of index $i$ gives

$$
\begin{aligned}
(q\Delta-B)k &\ge i-\tfrac12 \\
q\Delta-B &\ge (i-\tfrac12)/k \\
q\Delta &\ge B+(i-\tfrac12)(T-B)/255 \\
q &\ge \frac{B+(i-\tfrac12)(T-B)/255}{\Delta} \\
q_i &= \left\lceil\frac{B+(i-\tfrac12)(T-B)/255}{\Delta}\right\rceil .
\end{aligned}
$$

With the default 0 to −140 dBFS limits, adjacent transitions are $140/255\approx0.54902$ dB apart, about
55 codes. Only 14,000 code intervals span the nominal scale. The long runs below and above it are each
handled by a single fill.

### Linear amplitude scale

Let $A_{\mathrm{ref}}$ be the amplitude reference for the selected unit and $A_{\mathrm{top}}$ the current
linear Top. With the calibration and density offset in dB, the existing `kl` is

$$
K_l = \frac{255 A_{\mathrm{ref}}}{A_{\mathrm{top}}}\,10^{\mathrm{off}/20}.
$$

Since $\Delta/20=1/2000$, the forward rule is $x(q)=K_l\,10^{q/2000}$. The positive coefficient $K_l$
allows us to divide and take logarithms without reversing the inequality.

$$
\begin{aligned}
K_l\,10^{q/2000} &\ge i-\tfrac12 \\
10^{q/2000} &\ge (i-\tfrac12)/K_l \\
q/2000 &\ge \log_{10}\left((i-\tfrac12)/K_l\right) \\
q &\ge 2000\log_{10}(i-\tfrac12)-2000\log_{10}K_l \\
q_i &= \left\lceil C_i-D\right\rceil ,\\
C_i &= 2000\log_{10}(i-\tfrac12),\qquad D=2000\log_{10}K_l .
\end{aligned}
$$

The 255 values $C_i$ depend only on the coding step and the palette indices. Calculate them once on first
use. Changing Top, including an Auto adjustment, translates every boundary by the same amount before
rounding. Each new scale needs one logarithm for $D$ after computing `kl`, plus the rounding checks below.
A palette change leaves both $C_i$ and $D$ unchanged.

The first and last transitions have amplitudes $0.5/255$ and $254.5/255$ times Top. Their separation is

$$
\begin{aligned}
\Delta L
&=20\log_{10}(254.5/255)-20\log_{10}(0.5/255)\\
&=20\log_{10}(254.5/0.5)\\
&=20\log_{10}(509)\approx54.13\ \mathrm{dB}.
\end{aligned}
$$

That span covers about 5,413 codes. When both transitions fall inside the table, roughly 92% of its entries
take one of the two endpoint colours. Moving either transition outside the table shortens the interior further.

## Preserve the current rounding at every transition

The inverse formulas are exact in real arithmetic. Floating-point evaluation can move a transition across
an integer code. Even `q / 100` and `q * SG_DB` can differ in their last bit. Use the inverse as a starting
point and correct it with the current forward expression, in the same order of operations as `sgColourTable`.

For an interior boundary the required condition is $I(q_i-1)<i\le I(q_i)$. If the preceding code already
qualifies, step down. If the candidate falls short, step up. At the lower endpoint only the candidate exists.
At the exclusive upper endpoint only the preceding code exists. Monotonicity makes these local conditions
sufficient for every code between adjacent boundaries.

This sketch shows the arithmetic used by `sgColourEdges` and the packed fills in `sgColourTable`.
It assumes the finite scales supplied by the current controls. The page allocates the arrays on first use.

```javascript
const edges = new Uint32Array(257);
const words = new Uint32Array(65536);
let linearEdges;

function buildEdges(s) {
    const top = s.top - s.off, bottom = s.bottom - s.off;
    const k = 255 / (top - bottom);
    const kl = s.lin ? 255 * s.ref * Math.pow(10, s.off / 20) / s.aTop : 0;
    if (kl && !linearEdges) {
        linearEdges = Float64Array.from(
            {length: 255}, (_, j) => 2000 * Math.log10(j + 0.5)
        );
    }
    const shift = kl ? 2000 * Math.log10(kl) : 0;

    // For 1 <= i <= 255, clipping to [0, 255] cannot change the test index(q) >= i.
    function index(q) {
        const v = q * SG_DB;
        return Math.round(kl ? kl * Math.pow(10, v / 20) : (v - bottom) * k);
    }

    edges[0] = 0;
    edges[256] = 65536;
    for (let i = 1; i <= 255; i++) {
        const estimate = kl ? linearEdges[i - 1] - shift
                            : (bottom + (i - 0.5) / k) / SG_DB;
        let q = Math.max(-32768, Math.min(32768, Math.ceil(estimate)));
        while (q > -32768 && index(q - 1) >= i) q--;
        while (q < 32768 && index(q) < i) q++;
        edges[i] = q + 32768;
    }
}

function fillColours(lut) {
    const palette = new Uint32Array(lut.buffer, lut.byteOffset, 256);
    for (let i = 0; i < 256; i++) {
        words.fill(palette[i], edges[i], edges[i + 1]);
    }
}
```

`sgLut` already supplies aligned RGBA bytes with alpha 255. Reading them as native words and storing them
through the same kind of view as `sg.line32` preserves the byte order without shifts or masks. The completed
`words` array can stay attached to `sg.colours` for the life of the page.

| Work for one linear table | Forward evaluations of a code | Other scale work |
| --- | ---: | --- |
| Original packed table | 65,536 | Compute `kl` once |
| Inverse with correction | 510 for 255 interior estimates that need no adjustment | Compute `kl` and one logarithm for the shift, after one-time setup |
| Binary search with the original rule | At most 4,335 | Compute `kl` once |
| Palette change with saved boundaries | 0 | Reuse all offsets |

Each forward evaluation in linear mode includes one power. Correction can take extra evaluations if an
estimate moves, and a clipped boundary needs only a one-sided check. Binary search is a simpler alternative
if avoiding the inverse is preferable. There are 65,537 possible insertion positions including the exclusive
end, hence at most 17 comparisons per transition and $255\times17=4335$ in total.

All variants still write 256 KiB for a full table. The inverse builder uses up to 256 nonempty bulk fills.
The reduction in arithmetic alone gives no elapsed-time ratio.

## Rebuild only what changed

`sgPrepare` checks the overall display key first. On a change, `sg.colKey` controls the bin mapping shared by
both renderers. For Canvas 2D, `sg.edgeKey` controls the scale boundaries and `sg.lut` identifies the active
palette. WebGL tracks its texture uploads independently through `sg.glStale` and `sg.glLutKey`.

| Change, with other inputs fixed | Frequency columns | Boundaries | Packed words | 2D image |
| --- | --- | --- | --- | --- |
| Incoming row, stable scale and valid image | Reuse | Reuse | Reuse | Paint new row |
| Palette only | Reuse | Reuse | Refill | Repaint retained rows |
| Effective dB limits or linear Top | Reuse | Recompute | Refill | Repaint retained rows |
| Frequency limits, axis type or frequency pixel count | Recompute | Reuse | Reuse | Repaint retained rows |
| History reset with same mapping and scale | Reuse | Reuse | Reuse | Paint only valid new rows |
| Return after skipped writes, same mapping and scale | Reuse | Reuse | Reuse | Repaint retained rows |

- The scale key uses the effective dB parameters `(bottom, k)` or the three inputs to `kl` after Auto has
  selected Top. Including the reference, offset and Top lets a palette change skip even the power in `kl`.
- A history reset invalidates the image. When its dimensions stay the same, the next paint overwrites every
  valid row and `drawSpectrogram` copies only those rows. Old pixels outside `sg.count` stay invisible.
- The page resizes the canvas only when its dimensions change and reuses the row image at fixed width.
- `sgLut` caches RGBA bytes on demand by colour map. All six palettes together cost $6\times256\times4=6144$
  bytes. One active packed table, one set of offsets and one set of linear constants suffice.

## Interpreting the existing benchmark

[Section 162.7](scripts_archive/sgram_precision/section162_7.md) compares the 16-bit drawing before and
after introducing the packed table. In the 2560 × 1350 window the reported median time per row fell from
52.5 to 21.2 µs, and a colour-map change from 43.1 to 24.7 ms. The stream's processor time remained within
the spread of the runs. Those measurements support keeping the direct per-pixel lookup. They leave the cost
of building the table itself unresolved.

[sgram16_bench.py](scripts_archive/sgram_precision/sgram16_bench.py) uses the
[original spectrogram benchmark](scripts_archive/webgl2d_prototype/sgram_gl_bench.py). Its `PARTS` block
switches palettes and times `drawSpectrogram()`. It leaves the Level axis at the page setting, which
[defaults to dB](../../frontend/web/index.html). A linear-scale case needs an explicit selection.

The reported `cmap_ms` includes the full retained-history repaint, column reduction, row transfers to Canvas
and final drawing. For example, 10 s at 93.75 rows/s reserves 938 rows. At 1,920 frequency pixels, a full
history has $938\times1920=1{,}800{,}960$ output pixels to recolour alongside the 65,536 table entries.
A faster builder only affects part of that operation. At a stable scale and palette the ordinary incoming
row already bypasses table construction.

## Correctness checks

[page_logic_check.js](../../frontend/checks/page_logic_check.js) compares every code against the original
forward rule using `q * SG_DB`. For each of the six palettes, the checks cover 28 dB preset pairs, four
additional offsets and nine linear cases. All $6\times41\times65536=16{,}121{,}856$ comparisons passed.
Each checks the palette index and all four RGBA bytes, so equal adjacent RGB entries cannot hide an index
error. The cases include fractional offsets, half steps, both saturated tails and transitions susceptible
to rounding in either direction.

The page checks also cover reuse on palette, scale and frequency changes, a history reset, returning from
a hidden tab and a peak leaving Auto's history. The functional checks in
[sgram_gl_render_check.py](../../frontend/checks/sgram_gl_render_check.py) passed in headless Edge with
hardware and software WebGL, including the comparison with Canvas 2D and fallback on context loss.

## Further measurements

A later comparison with `a865db44` should separate cold setup, a new scale, a palette-only refill and a
full history repaint. Include dB and linear scales and keep the existing steady-stream case as a control.

A 2D mirror of the reduced 16-bit codes remains a separate option. It would allow recolouring without
repeating the frequency reduction. Its extra storage is $2F C$ bytes for $F$ columns and $C$ rows, or
15 MiB for 1,920 × 4,096. The current implementation keeps only the original history and the 2D image
for that path.
