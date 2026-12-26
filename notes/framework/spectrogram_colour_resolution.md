# Spectrogram colour resolution and the 16-bit level range

**Decision.** Keep the six 256-entry colour maps and the 0.01 dB level coding. The default 140 dB span
contains **14,001 possible stored levels**. The display assigns them to 256 palette indices, spaced about
**0.549 dB** apart. The cursor and slices still use the stored levels. A longer palette can be evaluated
independently of the level encoding.

This note records the design at `a958e419` and the calculations needed to revisit it. The companion
[Canvas 2D colour table note](spectrogram_colour_lut.md) derives the inverse thresholds, rounding corrections
and cache rules used to build the lookup table.

## Four quantities with different roles

| Quantity | Current representation | What it controls |
| --- | --- | --- |
| Stored level | Signed 16-bit code $q$, 0.01 dB per count | Frequency-bin history, cursor and slice data |
| Palette index | Integer from 0 to 255 | Which entry represents the level on the chosen scale |
| Palette entry | Three 8-bit colour components and an opaque alpha byte | The RGB triplet used to paint a data pixel |
| Expanded Canvas table | 65,536 packed 32-bit words, 256 KiB | Direct lookup of a pixel by signed level code |

The 256 samples come from the six Matplotlib 3.10.6 tables copied into
[colormaps.js](../../frontend/web/colormaps.js) by [make_colormaps.py](../../frontend/tools/make_colormaps.py).
This preserves the published samples and keeps the Canvas and WebGL palettes consistent. The choice also
has a familiar precedent. [Matplotlib's colormap guide](https://matplotlib.org/stable/users/explain/colors/colormap-manipulation.html)
describes Viridis as a 256-entry listed map. Asking a listed map for more samples can repeat colours.
[MathWorks documents](https://www.mathworks.com/help/matlab/ref/parula.html) a default of 256 entries
since MATLAB R2019b, up from 64. An existing figure can use a different length and `parula(m)` specifies
one explicitly. Both systems support other lengths.

## Why 14,001 codes fall inside the default scale

[The gateway](../../gateway/src/gw_core.cpp) converts the spectrogram's dBFS values to signed centidecibels
in `bin_append_centi_db`. [The main page](../../frontend/web/app.js) recognises bit 21 of the binary
header and keeps the codes in `sg.rows`. For a finite source level $L$ in dBFS the encoder rounds half
away from zero and saturates at the two signed limits. NaN maps to the lowest code.

$$
q=\operatorname{clip}_{[-32768,32767]}\bigl(\operatorname{round}_{\text{half away}}(100L)\bigr),
\qquad v=0.01q,\qquad j=q+32768 .
$$

Here $v$ is the decoded level and $j$ the Canvas table address. Thus $q=-32768$ maps to address 0 and
$q=32767$ to address 65,535. There are 65,536 codes and 65,535 intervals. The representable endpoints are
−327.68 and +327.67 dBFS, a span of 655.35 dB. This is the encoding range. The actual signal population
depends on the input and processing. For example, [the gateway's power calculation](../../gateway/src/processing.cpp)
in `sgram_segment_done` floors a bin at $10\log_{10}(0.5\times10^{-30}/0.5)=-300$ dBFS.

Use the [default display limits](../../frontend/web/index.html) with no calibration or density offset.
Both endpoints land exactly on codes. Counting inclusively gives

$$
\begin{aligned}
-140 &\le 0.01q \le 0 \\
-14000 &\le q \le 0 \\
N_{\rm in}&=0-(-14000)+1=14001 \\
100N_{\rm in}/65536&\approx21.36\%.
\end{aligned}
$$

| Region | Codes, inclusive | Canvas addresses | Count | Share of code space |
| --- | ---: | ---: | ---: | ---: |
| Below −140 dBFS | −32,768 to −14,001 | 0 to 18,767 | 18,768 | 28.64% |
| −140 through 0 dBFS | −14,000 to 0 | 18,768 to 32,768 | 14,001 | 21.36% |
| Above 0 dBFS | 1 to 32,767 | 32,769 to 65,535 | 32,767 | 50.00% |

These percentages describe possible codes. They say nothing about the percentage of observed bins within
the scale. Each bin takes two bytes wherever it falls. A change of scale can reveal previously saturated
levels because the original codes remain in the ring.

For other dB settings let $B$ and $T$ be the displayed Bottom and Top after subtracting the level offset,
so both are in the original dBFS reference. For a step $\Delta=0.01$ dB, the inclusive count is

$$
\begin{aligned}
q_{\min}&=\max(-32768,\lceil B/\Delta\rceil),\\
q_{\max}&=\min(32767,\lfloor T/\Delta\rfloor),\\
N_{\rm in}&=\max(0,q_{\max}-q_{\min}+1).
\end{aligned}
$$

## From a level to a palette index

### dB scale

For $N$ entries, $N-1$ intervals separate the first and last indices. The nearest-entry rule is

$$
I(q)=\operatorname{clip}_{[0,N-1]}\left(
\operatorname{round}\left[(N-1)\frac{q\Delta-B}{T-B}\right]\right).
$$

An increase of one in the unrounded index requires $(N-1)\Delta L/(T-B)=1$. Hence the nominal spacing is
$\Delta L=(T-B)/(N-1)$. At 140 dB and $N=256$ this is $140/255=0.5490196\ldots$ dB, or about 55 codes.

**Endpoint colours extend inside the scale.** The page rounds a half-index up, so the first transition occurs at 0.5.
The last occurs at 254.5. The first code reaching index $i$ is
$q_i=\lceil100[-140+140(i-0.5)/255]\rceil$. Substitution gives $q_1=-13972$ and $q_{255}=-27$.
Consequently, 28 in-range codes at each end already use the endpoint colour.

| Default palette index | Codes, inclusive | Count over the entire table |
| --- | ---: | ---: |
| 0 | −32,768 to −13,973 | 18,796 |
| 1 through 254 | −13,972 to −28 | 13,945 |
| 255 | −27 to 32,767 | 32,795 |

The following spacings are in dB per index. At spacings below 0.01 dB, adjacent stored codes can skip
palette entries. Duplicate RGB triplets can also collapse adjacent indices to the same displayed colour.

| Display span | 256 entries | 512 | 1,024 | 2,048 | 4,096 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 20 dB | 0.07843 | 0.03914 | 0.01955 | 0.00977 | 0.00488 |
| 60 dB | 0.23529 | 0.11742 | 0.05865 | 0.02931 | 0.01465 |
| 100 dB | 0.39216 | 0.19569 | 0.09775 | 0.04885 | 0.02442 |
| 140 dB | 0.54902 | 0.27397 | 0.13685 | 0.06839 | 0.03419 |
| 200 dB | 0.78431 | 0.39139 | 0.19550 | 0.09770 | 0.04884 |

### Linear amplitude scale

Let $A$ be the displayed RMS amplitude and $A_{\rm top}$ the selected or automatic Top. The unrounded
index is $(N-1)A/A_{\rm top}$. The first nonzero index, relative to Top, follows from

$$
\begin{aligned}
(N-1)A/A_{\rm top}&\ge\tfrac12,\\
A/A_{\rm top}&\ge1/[2(N-1)],\\
L_1&=20\log_{10}\left(\frac{1}{2(N-1)}\right)=-20\log_{10}[2(N-1)].
\end{aligned}
$$

| Entries | First nonzero index, dB relative to Top | RGBA8 palette | Interior thresholds |
| ---: | ---: | ---: | ---: |
| 256 | −54.15 | 1 KiB | 255 |
| 512 | −60.19 | 2 KiB | 511 |
| 1,024 | −66.22 | 4 KiB | 1,023 |
| 2,048 | −72.24 | 8 KiB | 2,047 |
| 4,096 | −78.27 | 16 KiB | 4,095 |
| 65,536 | −102.35 | 256 KiB | 65,535 |

These are nominal index thresholds. A discrete input crosses a threshold on the next available code.
The first RGB change can occur later still. Neither threshold describes the noise floor of the instrument.
The 65,536-entry case is included for the arithmetic only. A WebGL implementation would need to check
the texture dimension limit before using a single row that wide.

## How many different RGB colours could a longer palette supply?

`sgLut` rounds each source component $c$ to $\operatorname{round}(255c)$ and sets alpha to 255. Counting
the distinct RGB triplets in the checked-in maps gives the first column below. The remaining columns are
a calculation for one possible extension. They use component-wise linear interpolation of the supplied
floating-point RGB values **before** rounding to bytes. The main spectrogram currently picks a single
palette entry per data pixel. Any interpolation between frequency bins happens on levels before this step.

| Map | Current 256 | 512 | 1,024 | 2,048 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Viridis | 254 | 417 | 551 | 611 | 652 |
| Magma | 256 | 478 | 608 | 703 | 741 |
| Inferno | 256 | 481 | 679 | 778 | 844 |
| Cividis | 255 | 400 | 483 | 533 | 555 |
| Plasma | 256 | 443 | 572 | 629 | 663 |
| Turbo | 256 | 512 | 852 | 1,098 | 1,229 |

At the current length the repeated pairs, using zero-based indices, are Viridis 112–113 at RGB (38, 130, 142)
and 129–130 at (32, 146, 140), and Cividis 100–101 at (101, 104, 112). These counts refer to the palette
alone. A plotted image can use a subset and add colours through overlays or blending.

To reproduce the counts, for each target row $j=0,\ldots,N-1$ set $u=255j/(N-1)$,
$a=\min(254,\lfloor u\rfloor)$ and $t=u-a$. For each of the three components of the source vector $C$,
form $\operatorname{round}(255[(1-t)C_a+tC_{a+1}])$. Count the distinct resulting triplets.
The cap at 254 makes the final sample use $t=1$ and the original last entry. This experiment interpolates
in the stored RGB coordinates with no colour-space conversion. It counts distinct byte triplets without estimating
perceptual separation.

For example, at 1,024 entries the first three Magma entries round to the same RGB triplet. Index 3 is the
first different one. In general, if $r$ is the first index whose RGB differs from entry zero, replace
$0.5$ in the linear threshold by $r-0.5$. Here the first change occurs at
$20\log_{10}(2.5/1023)\approx-52.24$ dB relative to Top, although the index starts changing at −66.22 dB.
A larger index range alone therefore gives no guarantee of better contrast at low levels.

## Extending the design

Keep 256 as the reference when comparing any alternatives. A useful first comparison would be 512 and
1,024 entries on smooth ramps and low-level tones. Check the first **different RGB value**, visible banding,
and agreement of the picture with the colour bar. The counts above already show diminishing gains for
several maps.

1. **Keep the original samples.** Generate a longer palette on demand from the floating-point source.
   If every original entry needs to survive at an exact node, use $N=255m+1$ for integer $m$, for example
   1,021 entries for four subdivisions. Include the length and interpolation rule in the palette cache key.
2. **Separate palette length from byte depth.** In [app.js](../../frontend/web/app.js), the factors
   converting levels to indices become $N-1$. The RGB byte multiplier and opaque alpha stay 255.
   Update `sgLut`, `sgColourEdges`, `sgColourTable`, the scale and display keys, `drawColourBar` and the
   [linear-axis help](../../frontend/web/index.html). There are $N-1$ transitions and $N+1$ offsets including
   the two sentinels. The linear constants depend on the transition index and coding step, so the cache must
   cover the requested length. The expanded Canvas table still takes $65536\times4=256$ KiB and the per-pixel
   operation remains one lookup and one store.
3. **Keep both renderers consistent.** [sgramgl.js](../../frontend/web/sgramgl.js) reads signed R16I levels
   and fetches the nearest palette texel from a 256 × 1 RGBA8 texture. Update its allocation, the scale
   uniforms supplied by `drawSpectrogram` and the shader clamp together. Filtering a pre-rounded RGBA8
   texture can yield different bytes from interpolating floating-point components before rounding.
4. **Audit shared consumers before changing the source arrays.** [Zoom Spectrum](../../frontend/web/zoomspectrum.js)
   and the [WebGL waterfall](../../frontend/web/wf3dgl.js) use 255 as the last index. The
   [Canvas waterfall](../../frontend/web/wf3d.js) samples nine gradient stops. The scope and
   [X–Y persistence](../../frontend/web/xy.js) paths also use 256 possible input intensity bytes.
   Their input range is independent of the palette length.
5. **Verify every code.** Extend [page_logic_check.js](../../frontend/checks/page_logic_check.js) for each
   proposed length. Compare both indices and RGBA bytes with the direct scale rule, including empty runs,
   ties, fractional offsets, saturation, palette changes and Auto. Use the
   [spectrogram render checks](../../frontend/checks/sgram_gl_render_check.py) for the Canvas and WebGL
   pictures. Preserve the current 256-entry results as the compatibility case.

### Changing the level coding would be a separate decision

If finer stored levels ever become useful, the same two bytes could encode an unsigned offset scale
$v=L_0+q\Delta$ for $0\le q\le65535$. Its upper endpoint is $L_0+65535\Delta$. For fixed endpoints,
$\Delta=(L_{\max}-L_0)/65535$.

| Possible encoding | Lowest dBFS | Highest dBFS | Step in dB |
| --- | ---: | ---: | ---: |
| Current signed centidecibels | −327.68 | +327.67 | 0.01 |
| Unsigned with a −300 dBFS origin | −300 | +27.675 | 0.005 |
| Unsigned with 256 counts per dB | −236 | +19.99609375 | 0.00390625 |
| Unsigned across 220 dB | −200 | +20 | ≈0.003357 |
| Unsigned across 160 dB | −140 | +20 | ≈0.002441 |

Only the first row is implemented. The alternatives trade range for finer spacing. They would need an
explicit [wire-format change](interfaces.md), agreed clipping and missing-value rules, and matching
updates to the gateway, history, cursor, slices, waterfall and shader decoding. A palette extension alone
can leave all of those measurement semantics intact.
