"""Plan Section 156.6 and 156.7 (section156.md beside this script): the estimates replaced by what sgram_draw_bench.py
measured (the rows, the repaint, a draw and its copy, the stream's processor time, the rows into pixel rows, WebGL2's
texture limit on this computer), Table 375 rewritten with them, and the user's choices for the row limit recorded.
Each replacement must find its text exactly once. Run from this folder: python edit_section156_results.py"""
from pathlib import Path

P = Path(__file__).resolve().parent / "section156.md"

COSTS_OLD = r"""**What the drawing costs now.** For each row the page reduces the row's bins to the plot's pixel columns, the largest
bin in each column (`sgColumns`), looks each column's colour up in the colour map's table, and writes the row into a
picture of $F$ columns by `cap` rows with `putImageData` (`sgPaintRow`); $F$ is the plot area's width in device pixels
and `cap` the rows that the history holds, $\lceil 10\ \mathrm{s} / 10.67\ \mathrm{ms} \rceil = 938$ at the defaults
(`sgReset`). On the mini PC this came to 3.7 ms of each second (performance_review.md, "Where a page's time went"),
$3.7\ \mathrm{ms} / 93.75 = 39\ \mu\mathrm{s}$ a row. At each draw, about 30 a second, the page copies the whole picture
into the plot area (`drawSpectrogram`): one to one across, since the picture is as wide as the plot area, and scaled
from 938 rows to the plot area's height and flipped, with image smoothing off, in two parts once the ring has wrapped. A
change of Top or Bottom of the colour scale, of the colour map, of the units or of the calibration offset colours every
kept row again (`sgPrepare`), $938 \times 39\ \mu\mathrm{s} \approx 37$ ms on the mini PC, one long frame for each
change; a change of the frequency axis or of the plot's size reduces them all again as well.

Where the browser draws its 2D canvases on the processor, the copy is pixel work. The 3D window's scaled copy took
19.93 ms for 1944 by 1600 device pixels with image smoothing off (Table 357), 6.4 ns a pixel, against 0.67 ns for a
copy of the same size, in a run about 1.8 times slower than the one before it. If the spectrogram's copy costs the
same for each pixel, it takes 3.6 ms (that run's 6.4 over its 1.8) to 6.4 ms a frame for each million pixels of plot
area, 110 to 190 ms of each second at 30 draws; its own share of the main page's time has not been measured. Where the browser draws its 2D canvases on a
graphics processor (the row Canvas of `chrome://gpu` or `edge://gpu`, "Hardware accelerated"; on this computer,
Section 153.1), the picture is a texture, each row's `putImageData` an upload of that row, and the copy one textured
rectangle that the graphics processor draws: maia-sdr's method in all but the colouring. The processor time left is
the scripts' and the GPU process's. For Section 153's streaming plot, drawing on the graphics processor took Edge's
processes from 88.6 to 75.3 % of a core, the renderers falling from 71.9 to 3.0 % while the GPU process rose from 15.1
to 69.9 % (Table 360)."""

COSTS_NEW = r"""**What the drawing costs now, measured.** For each row the page reduces the row's bins to the plot's pixel columns,
the largest bin in each column (`sgColumns`), looks each column's colour up in the colour map's table, and writes the
row into a picture of $F$ columns by `cap` rows with `putImageData` (`sgPaintRow`); $F$ is the plot area's width in
device pixels and `cap` the rows that the history holds, $\lceil 10\ \mathrm{s} / 10.67\ \mathrm{ms} \rceil = 938$ at
the defaults (`sgReset`). At each draw, about 30 a second, the page copies the whole picture into the plot area
(`drawSpectrogram`): one to one across, since the picture is as wide as the plot area, and scaled from 938 rows to the
plot area's height and flipped, with image smoothing off, in two parts once the ring has wrapped. A change of Top or
Bottom of the colour scale, of the colour map, of the units or of the calibration offset colours every kept row again
(`sgPrepare`); a change of the frequency axis or of the plot's size reduces them all again as well. On the mini PC the
rows came to 3.7 ms of each second (performance_review.md, "Where a page's time went"),
$3.7\ \mathrm{ms} / 93.75 = 39\ \mu\mathrm{s}$ a row.

`scripts_archive/waterfall_webgl/sgram_draw_bench.py` measured the rest on this computer. It runs the main page's own
code in a headless Edge, the page served without an engine or a gateway as the render checks serve it, and hands it
made-up messages in the gateway's format through the page's own handling of them (`sgAddRows`, `forwardWaterfall`,
`requestDraw`), at the spectrogram's defaults, in three windows: 1400 by 900 CSS pixels at pixel ratios of 1 and 2,
whose plot area is 914 by 194 CSS pixels (0.18 and 0.71 million device pixels), and 2560 by 1350 at 1, with a plot
area of 2074 by 344 (0.71 million). Each was run with the drawing and the compositing on the processor
(`--disable-gpu`) and with the graphics processor, the Intel Iris Xe, allowed, Edge then reporting its 2D canvas
drawn by the graphics processor. Table 375 gathers the results; in the three windows, in that order:

- **A row** took 38, 31 and 36 µs on the processor, as the mini PC's 39 µs. With the graphics processor it took 39 µs
  where the picture was 914 columns wide and 101 and 104 µs where it was 1828 and 2074, the row going into a canvas
  that the graphics processor keeps.
- **The repaint** of the 938 rows took 36, 40 and 44 ms on the processor (medians of seven; single repaints 28 to
  88 ms), and 30, 110 and 89 ms with the graphics processor: one long frame for each change of the colour scale.
- **A draw** took 2.0, 5.3 and 4.5 ms on the processor, each followed by a read-back of one pixel so that the drawing
  is done inside the time (Table 357's method). The copy alone, `drawSpectrogram`'s own lines for it, took 0.5, 2.7
  and 2.5 ms, 2.8 to 3.8 ms for each million plot pixels, against 1.3 to 1.7 ms for a copy of the same size without
  scaling: at 30 draws a second, 15 to 81 ms of each second for the copy and 60 to 160 ms for the whole draw. The
  estimate taken from the 3D window's copy, 3.6 to 6.4 ms for each million pixels, was high: this copy is 1.7 to 2.8
  times a copy without scaling, where the 3D window's was nine. With the graphics processor the script's own share
  of a draw was 0.7 to 0.8 ms and of the copy at most 0.1 ms, the timer's resolution here; there the read-back was
  left out, since it would time the read-back and can move a canvas to the processor.
- **The whole stream,** 30 messages and 93.75 rows a second, took Edge's processes 27, 46 and 27 % of a core on the
  processor (the renderers 21 to 31 %) and 32, 30 and 39 % with the graphics processor (the renderers 15 to 20 %, the
  GPU process 15 to 18 %), against 1 to 7 % with the page idle; the three rounds of 10 s spread by up to a third.
  Drawing on the graphics processor moved part of the work into the GPU process and saved processor time only at a
  pixel ratio of 2, as for Section 153's streaming plot, where Edge's processes went from 88.6 to 75.3 % of a core
  (Table 360)."""

D4_OLD = r"""It would save the colouring of each row (a part of its 39 µs) and the
`putImageData`; the 37 ms of repainting at each change of the colour scale or the colour map, which become a few
uniforms; and, on a browser that draws WebGL on a graphics processor but its 2D canvases on the processor, the copy's
pixel work above, which is where D4 gains most (the rows Canvas and WebGL2 of `chrome://gpu` tell which a browser
does). It would not save the bytes on the link, nor the reduction of each row's bins to columns, and on a browser that
already draws its 2D canvases on a graphics processor it saves little more than the colouring and the repaints. Without
WebGL2 on a graphics processor, `failIfMajorPerformanceCaveat` keeps the present drawing, as for D1."""

D4_NEW = r"""It would save the colouring of each row and its `putImageData`, which on this computer took
31 to 38 µs a row on the processor and 101 to 104 µs into a wide canvas that the graphics processor keeps; the repaint
at each change of the colour scale or the colour map, 36 to 44 ms on the processor and up to 110 ms with the graphics
processor here, which becomes a few uniforms; and, on a browser that draws WebGL on a graphics processor but its 2D
canvases on the processor, the copy's 2.8 to 3.8 ms for each million plot pixels a draw (the rows Canvas and WebGL2 of
`chrome://gpu` tell which a browser does). It would not save the bytes on the link, nor the reduction of each row's
bins to columns; how much of the GPU process's 15 to 18 % of a core it would leave was not measured, which is the
prototype's question (Table 374). Without WebGL2 on a graphics processor, `failIfMajorPerformanceCaveat` keeps the
present drawing, as for D1: on this computer Edge with the graphics processor turned off gave no WebGL2 context when
asked with it, and one drawn by Microsoft's software renderer (the Basic Render Driver) when asked without it."""

LIMIT_OLD = r"""<https://registry.khronos.org/OpenGL/specs/es/3.0/es_spec_3.0.pdf>), while `cap` reaches 4096 rows
(`SGRAM_MAX_ROWS`) and $F$ passes 2048 on a wide or dense screen; D4 reads the limit and keeps the present drawing
above it, or splits the ring into two textures."""

LIMIT_NEW = r"""<https://registry.khronos.org/OpenGL/specs/es/3.0/es_spec_3.0.pdf>; Edge reported 16384 on this computer's
Iris Xe), while `cap` reaches 4096 rows (`SGRAM_MAX_ROWS`) and $F$ passes 2048 on a wide or dense screen; D4 reads the
limit and keeps the present drawing above it, or splits the ring into two textures."""

SKIP_OLD = r"""and which ones it draws changes as the ring moves, so that a
short event can show in one frame and not in the next. This is read from the code (`imageSmoothingEnabled = false`
and the scale $h/938$ in `drawSpectrogram`), not seen on a screen. The fragment shader"""

SKIP_NEW = r"""and which ones it draws changes as the ring moves, so that a
short event can show in one frame and not in the next (`imageSmoothingEnabled = false` and the scale $h/938$ in
`drawSpectrogram`). The benchmark saw it: with the history at a floor of −150 dBFS and one row at 0 dBFS, the top of
the colour scale, moved on one row a draw, the row's colour showed in the plot area's middle column in 3 of 18, 3 of
11 and 3 of 12 draws for plot areas 194, 388 and 344 device pixels high, once every 4 to 5, every 2 and every 2 to 3
draws, as $938/h$ = 4.8, 2.4 and 2.7 says, on the processor and with the graphics processor alike. At the defaults the
rows move 3.1 a draw, so that a one-row event shows in about $h/938$ of the draws while it crosses the picture, 0.21
to 0.41 of them here. The fragment shader"""

TABLE_START = "| Part | Now, 2D canvases drawn on the processor |"
TABLE_NEW = r"""| Part | Now, 2D canvases drawn on the processor | Now, 2D canvases drawn by a graphics processor | maia-sdr | Case D4 |
|---|---|---|---|---|
| Bytes on the link | 386 kB/s, Eq. (555) | The same | 328 kB/s, 20 lines of 4096 floats a second | The same as now |
| What sets the rate of rows or lines | The transforms, averaged above 100 a second | The same | The spectrum rate that the user sets, the FPGA averaging | The same as now; cases T1 and T2 below |
| Each row on the page | The largest bin of each column, a colour from the table, `putImageData`: 31 to 38 µs on this computer, 39 µs on the mini PC | The same, the row going into the canvas the graphics processor keeps: 39 µs at 914 columns, 101 to 104 µs at 1828 and 2074 | The logarithm of 4096 values; the new lines uploaded at the next frame | The largest bin of each column, one `texSubImage2D` of $4F$ bytes; no colouring; not measured |
| Each draw, about 30 a second | 2.0 to 5.3 ms, of which the picture's copy, scaled from 938 rows to $h$, 0.5 to 2.7 ms: 2.8 to 3.8 ms for each million plot pixels | 0.7 to 0.8 ms of script, the copy at most 0.1 ms; the pixels in the GPU process | One rectangle; the level's colour found in the fragment shader | As maia-sdr |
| The stream at the defaults, Edge's processes (% of a core) | 27 to 46, the renderers 21 to 31 | 30 to 39, the renderers 15 to 20, the GPU process 15 to 18 | — | Not measured |
| A change of Top, Bottom, colour map, units or calibration | Every kept row coloured again: 36 to 44 ms | The same: 30 to 110 ms | Uniforms, or a new colour-map texture | Uniforms, or a new colour-map texture |
| A change of the frequency axis or the plot's size | Every kept row reduced and coloured again | The same | — | Every kept row reduced and uploaded again |
| The kept rows into the plot's pixel rows | The nearest row for each pixel row: a one-row event shows in about $h/938$ of the draws (measured 3 of 11 to 3 of 18 draws, moving one row a draw) | The same, measured alike | Linear filtering of its 512 lines | The largest level of each pixel row's rows |
| The bins into the plot's pixel columns | The largest bin of each column | The same | Linear filtering of 4096 bins without mipmaps: the two nearest each pixel | The largest bin of each column, as now |
| What it needs | Any browser | A browser whose row Canvas reads "Hardware accelerated" | WebGL2 | WebGL2 on a graphics processor and textures of $F$ by `cap` (16384 on this computer); otherwise the present drawing |"""

CAPTION_OLD = r"""*Table 375. The main page's spectrogram drawn now, by maia-sdr's waterfall, and as case D4 would draw it: what crosses
the link and what each part of the drawing costs, at the spectrogram's defaults (48 kHz, 2048 points, 75 % overlap,
10 s of history: 93.75 rows a second, 938 kept); $F$ the plot area's width and $h$ its height in device pixels.*"""

CAPTION_NEW = r"""*Table 375. The main page's spectrogram drawn now, by maia-sdr's waterfall, and as case D4 would draw it: what crosses
the link and what each part of the drawing costs, at the spectrogram's defaults (48 kHz, 2048 points, 75 % overlap,
10 s of history: 93.75 rows a second, 938 kept); $F$ the plot area's width and $h$ its height in device pixels. The
present drawing's times on this computer by `sgram_draw_bench.py`, a headless Edge, in windows of 1400 by 900 CSS
pixels at pixel ratios of 1 and 2 and of 2560 by 1350 at 1 (medians; one run of three rounds); the mini PC's from
performance_review.md.*"""

END_OLD = r"""Whether D4 is worth building rests on what the user's browsers do. On a computer whose browser draws its 2D canvases
on a graphics processor, it saves the colouring and the repaints but not the copy; on one that draws its 2D canvases on
the processor and WebGL on a graphics processor, it saves the copy as well; without a graphics processor it does
nothing. The prototype of Table 374 can measure the present spectrogram's copy and D4's on this computer both ways. For
remote operation over a slow link, only T1 and T2 change anything. The cases for the user are D4 (Table 374), T1 and
T2, alone or together."""

END_NEW = r"""Whether D4 is worth building rests on what the user's browsers do and on what the prototype of Table 374 finds for
D4's own costs. Drawing on the processor, the copy is the larger part of each draw, and D4 removes it where WebGL has a
graphics processor; with a graphics processor for both, D4 removes the rows' uploads into a wide canvas (about 100 µs
each here) and the long repaints, and what it leaves in the GPU process is open; without a graphics processor it does
nothing. For remote operation over a slow link, only T1 and T2 change anything. The cases for the user are D4
(Table 374), T1 and T2, alone or together; T2 is taken up in Section 156.7."""

CHOICES_OLD = r"""- **Where the setting sits.** (a) Among the spectrogram's settings on the main page, beside Overlap and History. (b) In
  the spectrogram's FFT dialog ("Spectrogram: FFT length and window", `app.js`, `FFT_TARGETS.spectrogram`), beside
  the length that, with the overlap, sets how fast the transforms come, so that the main panel stays as it is."""

CHOICES_NEW = CHOICES_OLD + r"""

**The user's choices.** The values (a), 100 and lower; the combining (b), a choice between the power mean and a peak
hold; the place (b), the spectrogram's FFT dialog. The limit is therefore a list of 100, 50, 25, 10 and 5 rows a
second at most, with a second list for the power mean or the peak hold, both in the FFT dialog and both kept with the
spectrogram's settings in the gateway's state and in presets; the defaults are 100 and the power mean, as now."""


def main():
    s = P.read_text(encoding="utf-8")
    for old, new in ((COSTS_OLD, COSTS_NEW), (D4_OLD, D4_NEW), (LIMIT_OLD, LIMIT_NEW), (SKIP_OLD, SKIP_NEW),
                     (CAPTION_OLD, CAPTION_NEW), (END_OLD, END_NEW), (CHOICES_OLD, CHOICES_NEW)):
        if s.count(old) != 1:
            raise SystemExit(f"not found once: {old[:70]!r}")
        s = s.replace(old, new)
    lines = s.split("\n")
    at = [k for k, ln in enumerate(lines) if ln.startswith(TABLE_START)]
    if len(at) != 1:
        raise SystemExit("the table's head not found once")
    end = at[0]
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    lines[at[0]:end] = TABLE_NEW.split("\n")
    s = "\n".join(lines)
    P.write_text(s, encoding="utf-8")
    long = [k + 1 for k, ln in enumerate(s.split("\n")) if len(ln) > 120 and not ln.startswith("|")]
    print("written; lines over 120 outside tables:", long)


if __name__ == "__main__":
    main()
