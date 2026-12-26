## 162. The spectrogram's levels need only 16 bits: half the bytes on the link and in memory, and no colour changes

The user asked whether the spectrogram's levels, or the arithmetic that turns them into colours, could use a lower
precision, 16 bits for instance, to save speed or bandwidth with little effect on what is seen. A level needs to be
precise only to well under one step of the colour scale, and 16 bits a level meet that everywhere the scale can reach,
where the present 32 bits are three to four orders of magnitude finer than any colour step (Eq. 559, Figure 479).
Sixteen bits halve the bytes on the link, in the page's ring of rows and in the graphics processor's store (Eq. 560,
Table 383). Eight bits or a 4-bit ADPCM, as two open web receivers use, would move colours visibly at narrow spans and
on the linear scale. Nothing is built; Section 162.5 sets out the ways for the user.

### 162.1 Where the levels are made, where they travel and what they must keep

The spectrogram's rows are made in the gateway, not the engine: for each transform `sgram_segment_done`
(`gateway/src/processing.cpp`) turns each bin's power $p$ into $L = 10 \log_{10}(\max(p, 0.5 \times 10^{-30}) / 0.5)$
dBFS as a 32-bit float, so that a level lies between the floor of $-300$ dBFS and about $+3$ dBFS. `main_send_traces`
(`gateway/src/main_page.cpp`) sends them as 32-bit floats after the rows' flags, and the queue's join of waiting
messages (`sgram_layout` and `spectrogram_join` in `gateway/src/server.cpp`) counts on 4 bytes a level. On the main page
`sgAddRows` copies each row into a ring of 32-bit floats of at most 4096 rows and 64 MiB (`SGRAM_MAX_ROWS`,
`SGRAM_MAX_BYTES`), keeps its largest level for linear Auto, and reduces it to the plot's $F$ pixel columns
(`sgReduce`). With WebGL the reduced rows go into a texture of $F$ by `cap` 32-bit floats (R32F, Section 156.9); in 2D
`sgPaintRow` colours each column, on the linear scale with a `Math.pow` for each. The 3D window gets copies of the rows
as 32-bit floats. No other client reads these messages: the Python client computes its own spectrogram
(`frontend/scm_client/processing.py`).

What a level must keep is set by the colour scale. The page maps Top to Bottom on 256 colours, so one colour is
$\Delta c$ wide in dB; on the linear scale the colour index is $j = \mathrm{round}(255\,A/A_\mathrm{t})$ (Eq. 365), with
$A \propto 10^{L/20}$, so that $\mathrm{d}j/\mathrm{d}L = 255\,(A/A_\mathrm{t})\,\ln 10 / 20$ and one step at the
scale's top, $A = A_\mathrm{t}$, is $\Delta L_\mathrm{lin}$ wide:

$$
\Delta c = \frac{L_\mathrm{top} - L_\mathrm{bottom}}{255}, \qquad
\Delta L_\mathrm{lin} = \frac{20}{255 \ln 10}\ \mathrm{dB},
\tag{558}
$$

with $L_\mathrm{top}$ and $L_\mathrm{bottom}$ Top and Bottom of the colour scale in dBFS. Top is chosen from 0 to $-60$
dBFS and Bottom from $-80$ to $-200$ dBFS (`sg-top`, `sg-bottom` in `frontend/web/index.html`), the defaults 0 and
$-140$. Substituted: at the default span $\Delta c = 140 / 255 = 0.549$ dB; at the narrowest, Top $-60$ and Bottom
$-80$, $\Delta c = 20 / 255 = 0.0784$ dB; and $\Delta L_\mathrm{lin} = 20 / (255 \times 2.3026) = 0.0341$ dB, the finest
of the three. An error under half a step moves a level across a colour's edge only when it lies within the error of that
edge, so that a colour changes by one step at most, and rarely.

### 162.2 The encodings and their errors

A float of $p$ fraction bits holds a level $L$ to half its last place, and a code of steps $q$ dB to half a step:

$$
\lvert e_p \rvert \le 2^{\lfloor \log_2 \lvert L \rvert \rfloor - p - 1}\ \mathrm{dB}, \qquad
\lvert e_q \rvert \le \frac{q}{2},
\tag{559}
$$

with $p = 23$ for the 32-bit float used now and $p = 10$ for the 16-bit float (IEEE 754 binary16), and $L$ in dB.
Substituted for the 16-bit float: at $L = -100$ dBFS, $\lfloor \log_2 100 \rfloor = 6$ and
$\lvert e_{10} \rvert \le 2^{6 - 11} = 0.0313$ dB; from $-128$ to $-256$ dBFS $2^{7 - 11} = 0.0625$ dB; below $-256$
dBFS $0.125$ dB; above $-64$ dBFS $0.0156$ dB or less. The script checks the bound against numpy's own rounding to 16
bits octave by octave from 1 to 300 dB, and the largest errors found equal it. For the 32-bit float the bound is
$2^{8 - 24} = 1.5 \times 10^{-5}$ dB at the floor. A 16-bit integer in hundredths of a dB, $q = 0.01$ dB, holds $-300$
to $+3$ dBFS as $-30000$ to $300$, within its range of $\pm 32767$, to $0.005$ dB; eight bits in steps of 1 dB hold a
range of 255 dB to $0.5$ dB.

Against Eq. 558 (Figure 479, Table 383): the 16-bit integer's $0.005$ dB is 0.009 of the default span's colour step,
0.064 of the narrowest span's and 0.15 of the linear scale's at its top. The 16-bit float's $0.0313$ dB above $-128$
dBFS is 0.057, 0.40 and 0.92 of them. Below $-128$ dBFS only spans of 80 dB or more reach (Bottom $-140$ dBFS or lower,
Top at most $-60$ dBFS), where $\Delta c$ is at least $80 / 255 = 0.314$ dB and the $0.0625$ dB error at most 0.20 of a
step, and below $-200$ dBFS, the lowest Bottom, every level takes the bottom colour whatever its error. Only a linear
scale whose top lies below $-128$ dBFS would see the 16-bit float's error grow to $0.0625 / 0.0341 = 1.8$ steps at its
top. Eight bits in steps of 1 dB move a level by up to $0.5$ dB, 0.91 of the default span's step, 6.4 of the narrowest
span's and 14.7 of the linear scale's: bands where the data change smoothly. A 4-bit ADPCM codes each level as a step
from the one before, its step size adapting over several bins, so that its error is not bounded by the code at all: it
is largest where the spectrum jumps, at the edges of a narrow line, which is where a measurement looks.

![Figure 479](figures/framework_sgram_level_precision.png)

*Figure 479. The largest rounding error of a spectrogram level stored in each encoding, by Eq. (559), against the level
from the floor of $-300$ dBFS to 0 dBFS: the 32-bit float used now, the 16-bit float of maia-sdr's waterfall texture, a
16-bit integer in hundredths of a dB as OpenWebRX scales its levels, and 8 bits in steps of 1 dB as KiwiSDR sends them
(rounded here; KiwiSDR truncates). The dashed lines are one colour step by Eq. (558): at the default span of 140 dB, at
the narrowest span of 20 dB, and on the linear scale at its top.*

The open web receivers chose as follows. maia-sdr sends 32-bit floats of linear power and keeps its waterfall's texture
in 16-bit floats of their logarithm (`texture_subimage::<R16f>` in `maia-wasm/src/waterfall.rs`; `R16f`, the `R16F`
internal format from `f32` data, in `maia-wasm/src/render/engine/texture.rs`; https://github.com/maia-sdr/maia-sdr).
OpenWebRX scales each dB level by 100 into a 16-bit integer and, when its `fft_compression` is `adpcm`, codes that in 4
bits with the coder reset at the start of each line (`encodeSample`, `(short) (input * 100)`, and
`FftAdpcmEncoder::process` in `src/lib/adpcm.cpp` of https://github.com/jketterl/csdr; `fft_compression` in
`csdr/chain/fft.py` and the decoder's division by 100 in `htdocs/openwebrx.js` of
https://github.com/jketterl/openwebrx). KiwiSDR sends a byte a bin, 0 to $-200$ dB as 255 to 55, and by default codes it
in 4-bit ADPCM beyond zoom level 0 (`compute_frame` in `rx/rx_waterfall.cpp`, https://github.com/jks-prv/KiwiSDR). The
two receivers are made for listening, where a level wrong by a dB beside a carrier does not matter; this program
measures.

### 162.3 What 16 bits save

Eq. 555 with $b$ bytes a level, and the history that the page's ring keeps:

$$
\begin{aligned}
B_b &= \bigl(b\,(N/2 + 1) + 1\bigr)\,R + 57\,m,\\
T &= \frac{1}{R}\,\min\!\Bigl(4096,\ \bigl\lceil t_\mathrm{H} R \bigr\rceil,\
\Bigl\lfloor \frac{2^{26}}{b\,(N/2 + 1)} \Bigr\rfloor\Bigr),
\end{aligned}
\tag{560}
$$

with $B_b$ the bytes a second on the link, $N$ the transform's length, $R$ the rows a second and $m$ the messages a
second as in Eq. 555, $T$ the seconds of rows kept, $t_\mathrm{H}$ the History asked for, 4096 the ring's most rows and
$2^{26}$ its 64 MiB (`sgReset`; at least 16 rows). At the defaults, 48 kHz, $N = 2048$ and 75 % overlap, $R = 93.75$ and
$m = 30$: $B_4 = 4101 \times 93.75 + 57 \times 30 = 386\,179$ B/s, the 386 kB/s measured (Section 156.6), and
$B_2 = 2051 \times 93.75 + 1710 = 193\,991$ B/s, 1.55 Mbit/s, under the 2 Mbit/s of the review's slow-link test, which
the 3.09 Mbit/s of 32-bit floats exceed. At 192 kHz with 87.5 % overlap and $N = 16384$, again 93.75 rows a second of
8193 bins: $B_4 = 32\,773 \times 93.75 + 1710 = 3.07$ MB/s (24.6 Mbit/s) and $B_2 = 1.54$ MB/s (12.3 Mbit/s).

The ring's 64 MiB bind before its 4096 rows once a row holds more than $2^{26} / (4096\,b)$ levels, 4096 bins for 32-bit
floats and 8192 for 16 bits. There 16 bits double the history: with History 60 s at 192 kHz and 87.5 %, from 2047 rows,
21.8 s, to 4095 rows, 43.7 s, at $N = 16384$, and from 511 rows, 21.8 s, to 1023, 43.6 s, at $N = 65536$; at 96 kHz and
$N = 65536$ from 43.6 s to the 60 s asked. At the defaults the 4096 rows bind first, 43.7 s for 60 s asked, whatever
$b$. The graphics processor's store of $F$ by `cap` levels halves too: 5.7 MiB to 2.9 MiB for a plot 1600 device pixels
wide with the default 938 rows, 60 MiB to 30 MiB for 3840 by 4096; the fragment shader reads about $\mathrm{cap}/h$
texels a pixel (Sections 156.6 and 156.9), and each read moves half the bytes.

What 16 bits would change in the processors' time was not measured. On the page each row's levels are copied, searched
for their largest and reduced once whatever the width; 16 bits halve the bytes read but add a decoding of each level, so
that little change is expected there. The gateway would round each level once, beside the transform's own work.

*Table 383. The encodings of a spectrogram level: their size, their largest error by Eq. (559) in dB and in colour steps
by Eq. (558) (at the default span of 140 dB, at the narrowest span of 20 dB, and on the linear scale at its top), the
bytes on the link by Eq. (560) at the defaults (48 kHz, 2048 points, 75 % overlap) and at 192 kHz with 16384 points and
87.5 % overlap, and who uses each.*

| Encoding | Bytes a level | Largest error | In colour steps: 140 dB, 20 dB, linear top | Link at the defaults | Link at 192 kHz, 87.5 % | Used by |
|---|---|---|---|---|---|---|
| 32-bit float (now) | 4 | $1.5 \times 10^{-5}$ dB at the floor | 0, 0, 0 | 386 kB/s, 3.09 Mbit/s | 3.07 MB/s, 24.6 Mbit/s | This program |
| 16-bit float | 2 | 0.0313 dB above $-128$ dBFS, 0.0625 dB to $-256$, 0.125 dB below | 0.057, 0.40, 0.92 above $-128$ dBFS | 194 kB/s, 1.55 Mbit/s | 1.54 MB/s, 12.3 Mbit/s | maia-sdr's waterfall texture |
| 16-bit integer, 0.01 dB steps | 2 | 0.005 dB | 0.009, 0.064, 0.15 | 194 kB/s, 1.55 Mbit/s | 1.54 MB/s, 12.3 Mbit/s | OpenWebRX, before its ADPCM |
| 8 bits, 1 dB steps | 1 | 0.5 dB | 0.91, 6.4, 14.7 | 98 kB/s, 0.78 Mbit/s | 0.77 MB/s, 6.2 Mbit/s | KiwiSDR |
| 4-bit ADPCM, 10 levels of padding a row | 0.5 | Not bounded by the code: largest at the edges of narrow lines | — | 50 kB/s, 0.40 Mbit/s | 0.39 MB/s, 3.1 Mbit/s | OpenWebRX and KiwiSDR, as an option |

### 162.4 The colour arithmetic itself

The fragment shader computes in `highp` floats, 32 bits. The OpenGL ES Shading Language 3.00 lets `mediump` be as coarse
as a 16-bit float (Section 4.5.1, Range and Precision), so that `mediump` arithmetic could add an error of the 16-bit
float's size to every colour, and whether any graphics processor here would run it faster was not checked; the shader's
cost lies in its reads of the store, which a 16-bit store halves. So no change of the shader's precision is proposed. In
2D, `sgPaintRow` on the linear scale computes `Math.pow(10, v / 20)` for each pixel column of each row; with the rows
kept as 16-bit integers a table of 65 536 colour indices, made again when the scale changes, would replace that with one
look-up. That gain was not measured either.

### 162.5 The ways for the user

- *L1, the link in 16-bit integers of 0.01 dB.* The gateway rounds each level as it packs the rows (`main_send_traces`),
  a bit of the message's `flags` says so, and the queue's join reads the size of a level from that bit (`sgram_layout`);
  the page takes both forms, so that the checks' made-up messages of 32-bit floats still work. Half the bytes on the
  link (Table 383), at most 0.15 of a colour step.
- *L2, the link in 8 bits or a 4-bit ADPCM.* A quarter or an eighth of the bytes, but colours move by several steps at
  narrow spans and on the linear scale, and the ADPCM's error is largest at narrow lines. Not proposed.
- *P1, the page's ring in the same 16-bit integers.* Half the ring's memory, so twice the history where the 64 MiB bind
  (Section 162.3); the largest level of a column is found on the integers, which rise with the level, and only the
  column's result is decoded. It goes with L1, or with a conversion of 32-bit floats as rows arrive.
- *G1, the store in 16-bit floats (R16F), as maia-sdr keeps it.* The page still hands over 32-bit floats and the browser
  converts them; half the store and of each read, at most 0.92 of a colour step above $-128$ dBFS.
- *G2, the store in 16-bit integers (R16I), the codes of L1 and P1.* Exact to 0.005 dB, half the bytes handed over too;
  the shader turns each code into dB, and the page reduces into integers.

Any of them would be measured before and after with `sgram_gl_bench.py` and `sgram_draw_bench.py` (Section 156.9) and
checked against the 32-bit drawing by `sgram_gl_render_check.py`.
