
### 162.7 The 2D drawing's table of every code's colour

Section 162.6 found the 2D drawing slower with the 16-bit codes where its runs agreed, since each column's code was
turned into dB before the colour's arithmetic, and the user chose to build the table of Section 162.4. It is built (main
a865db44). `sgColourTable` evaluates the scale's rule once for every code from $-32768$ to $32767$, Top, Bottom and the
offset, or on the linear scale $255\,A/A_\mathrm{t}$ (Eq. 365), and keeps each code's colour from the colour map as one
32-bit word whose bytes are R, G, B and 255 in memory order: 65 536 words, 256 KiB. `sgPrepare` makes the table again in
its 2D branch, where a change of the scale or the colour map colours every kept row again anyway. `sgPaintRow` takes
each column's largest code, or two codes interpolated and rounded to the nearest code as for WebGL, and stores that
code's word through a 32-bit view of the row's image, one look-up and one store a pixel, with no conversion into dB and
no `Math.pow` for each pixel on the linear scale. The colours are the rule's for every code, so that the picture is the
one the rule drew before. On the linear scale the table costs 65 536 evaluations of the power at each change of the
scale, against one for every pixel of every kept row before: 938 rows of 1400 columns are 1.3 million.

**What the checks found.** `page_logic_check.js` checks nine codes' words against the rule, from $-32768$ to $32767$, on
the linear scale and on the dB scale, and its earlier checks of the 2D picture's colours still pass. The 32 page checks
in Node pass, and the render checks in a headless Edge: `sgram_gl_render_check.py` (24), which compares the 2D picture
with WebGL's pixel by pixel, `plot_readouts_render_check.py` (81), `waterfall_render_check.py` (22) and
`zoom_render_check.py` (162). On the Linux test computer the package of a865db44 was built without a warning, passed all
150 package checks and was installed; `build.sh --run-checks` was not run again there, the change being the page's
alone.

**What the benchmark shows.** `sgram16_bench.py --coded --choices 2d` measured the 2D drawing on main before the table
(62dde517, the 16-bit codes) and with it, three runs each in the order that `table_bench_summary.py` records. The
medians of the three: a row took 19.3, 39.2 and 52.5 µs before the table in the windows of 1400 by 900 at ratios 1 and 2
and of 2560 by 1350, and 12.3, 23.5 and 21.2 µs with it, 0.64, 0.60 and 0.40 times as long; colouring every kept row
again after a change of the colour map took 19.8, 38.1 and 43.1 ms before and 12.8, 23.0 and 24.7 ms with the table,
0.65, 0.60 and 0.57 times as long. In each window one run with the table was slower than its other two (a row 18.5, 31.3
and 65.7 µs), as single runs on this computer have been before (Section 162.6), and the medians leave each of them out.
The stream's processor time stayed within its rounds' spread, 33 to 35 % of a core before and 30 to 34 % with the table.
Set beside Section 162.6's runs of the 32-bit floats, measured the same way an hour earlier, the 2D drawing with the
table is quicker than it was before the 16-bit levels as well: in the 2560 by 1350 window, where those runs agreed, a
row took 40.4 µs and colouring every row again 33.5 ms then, against 21.2 µs and 24.7 ms now.
