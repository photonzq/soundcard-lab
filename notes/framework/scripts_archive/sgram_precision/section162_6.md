
### 162.6 The 16-bit levels as built, and what the benchmark shows

The user chose L1, P1 and G2 of Section 162.5, and they are built (main 038f1605). The gateway packs each level as a
16-bit integer of 0.01 dB, rounded to the nearest, half away from zero, with NaN and anything below the range as
$-32768$ (`bin_append_centi_db`), and sets bit 21 of the header's flags; the queue's join takes the level's size from
that bit and never joins the two forms (`sgram_layout`). The main page keeps its ring in the same codes, two bytes a
level, so that its 64 MiB hold twice the rows; rows of 32-bit floats, as the checks make them, are coded by the
gateway's rule (`sgCode`). A row's largest level is found on the codes and kept in dB for linear Auto. With WebGL each
row is reduced into codes (an interpolation rounded to the nearest code) and the store is an R16I texture read with an
`isampler2D`, whose shader takes the largest code of the pixel's rows, turns it into dB and keeps the colour index
clamped as a float before its conversion (`webgl_drawing_review.md`, correctness case 1). The 2D colours, the cursor's
readout, the row and bin slices and the rows handed to the 3D window decode the codes into dB, the window still
receiving 32-bit floats. `interfaces.md` Sections 8 and 9.14 say so.

**What the checks found.** `queue_check` gains the 16-bit messages: 256 bins in 572 bytes against 1084 as floats, joined
among themselves to the expected 84 bytes for three rows of four bins, never with floats, and nine levels coded as the
rule says. `page_logic_check.js` gains the ring of 16-bit integers, a row of codes kept as it came with its largest
level $-12.34$ dBFS, floats coded as the gateway codes them, the same ring row from both forms, and the 3D window's rows
as floats in dB. The 32 page checks in Node and the render checks in a headless Edge pass: `sgram_gl_render_check.py`
(24, its WebGL drawing now from the R16I store), `plot_readouts_render_check.py` (81), `waterfall_render_check.py` (22)
and `zoom_render_check.py` (162). On the Linux test computer `build.sh --run-checks` from a fresh build of an export of
the commit passed with no compiler warning: 11 engine diagnostics, 43 gateway check programs and 32 page checks. Its
package was built without a warning, passed all 150 package checks and was installed there; the Windows package of the
same code built without a warning.

**What the benchmark shows** (Table 384, Figure 480). `sgram16_bench.py` ran Section 156.9's benchmark on an export of
main before the change (7caca43a, messages of 32-bit floats) and of the change (messages of 16-bit codes, as the gateway
now sends them): a headless Edge with the graphics processor allowed, the spectrogram's defaults, three windows, the 2D
canvas and WebGL. It ran twice, the second time in the reverse order. The bytes a row of the messages fell from 4117.1
to 2067.1, a ratio of 0.502, so that by Eq. 560 the link at the defaults carries 194 kB/s instead of 386 kB/s. The
page's processor time did not fall. The same code's two runs differ by up to a factor of four in the smaller windows (a
2D row 17.5 and 73.5 µs before the change), so that those windows show no change either way. In the 2560 by 1350 window
the 2D drawing's two runs agree within 2 % for each version, and there it took 12 % longer a row (40.4 to 45.1 µs) and
27 % longer to colour every kept row again after a change of the colour map (33.5 to 42.7 ms): the 2D colouring now
decodes each column's code before its arithmetic. WebGL's two runs after the change differ by 40 % in that window (20.8
and 29.5 µs a row), so that its 17.0 to 25.2 µs is not settled. WebGL's draw after a change of the colour map stayed at
1.6 to 1.9 ms, and the stream's processor time stayed within its rounds' spread. The gains of the 16 bits are therefore
the bytes on the link and the memory of the ring and of the texture, as Section 162.3 expected, and not the page's time;
the table of colour indices of Section 162.4 would remove the 2D decoding and its `Math.pow` for each pixel, and was not
built.

*Table 384. The main page's spectrogram before the 16-bit levels (32-bit floats) and after them (16-bit codes): the time
a row takes on the page (`sgAddRows`: the row kept, its largest level, and its reduction and upload with WebGL or its
colouring with the 2D canvas), the draw after a change of the colour map, and the stream's processor time of Edge's
processes (the median of three rounds of 10 s; in brackets each run, then the range of all six rounds), each the mean of
two runs, at the defaults (48 kHz, 2048 points, 75 % overlap, 10 s of history), in a headless Edge with the graphics
processor allowed, on this computer; and the bytes a row of the messages.*

| Drawing, window | A row, before (µs) | A row, after (µs) | Colour map, before (ms) | Colour map, after (ms) | Stream, before (% of a core) | Stream, after (% of a core) |
|---|---|---|---|---|---|---|
| 2D, 1400 × 900, ratio 1 | 45.5 (17.5, 73.5) | 20.1 (20.7, 19.5) | 32.6 (17.9, 47.3) | 20.5 (20.8, 20.2) | 35.7 (34.0, 37.5; 26.0 to 47.2) | 35.0 (37.2, 32.9; 28.8 to 45.5) |
| 2D, 1400 × 900, ratio 2 | 62.5 (38.3, 86.7) | 44.3 (49.3, 39.3) | 50.5 (29.8, 71.2) | 40.4 (41.3, 39.4) | 34.8 (35.2, 34.4; 21.5 to 43.2) | 30.0 (28.5, 31.5; 20.1 to 40.2) |
| 2D, 2560 × 1350, ratio 1 | 40.4 (40.8, 40.0) | 45.1 (45.0, 45.2) | 33.5 (33.2, 33.9) | 42.7 (42.6, 42.8) | 30.6 (27.2, 34.0; 17.6 to 35.1) | 35.2 (38.9, 31.5; 27.4 to 47.6) |
| WebGL, 1400 × 900, ratio 1 | 12.4 (11.2, 13.7) | 10.0 (10.2, 9.8) | 1.8 (1.7, 1.9) | 1.7 (1.6, 1.8) | 31.8 (32.3, 31.4; 28.5 to 43.2) | 35.6 (39.4, 31.8; 31.0 to 42.2) |
| WebGL, 1400 × 900, ratio 2 | 23.9 (16.2, 31.7) | 16.2 (16.8, 15.5) | 1.8 (1.7, 1.8) | 1.8 (1.8, 1.7) | 35.0 (33.5, 36.5; 26.6 to 45.8) | 31.9 (31.9, 31.8; 26.8 to 36.1) |
| WebGL, 2560 × 1350, ratio 1 | 17.0 (16.8, 17.2) | 25.2 (20.8, 29.5) | 1.8 (1.9, 1.7) | 1.9 (1.9, 1.8) | 25.7 (26.0, 25.4; 24.0 to 30.1) | 32.5 (35.2, 29.7; 25.4 to 35.7) |
| Bytes a row of the messages | 4117.1 | 2067.1 | | | | |

![Figure 480](figures/framework_sgram16_bench.png)

*Figure 480. The time a row of the spectrogram takes on the main page before the 16-bit levels (32-bit floats, grey) and
after them (16-bit codes, blue), for the 2D canvas and WebGL in three windows, the mean of two runs of
`sgram16_bench.py` with each run as a dot (Table 384). Only the 2D drawing in the 2560 by 1350 window has runs that
agree for both versions, and there the 16-bit codes take 12 % longer; elsewhere the runs differ more than the versions.*
