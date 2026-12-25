### 142.5 As the user decided: the plot box crops the picture, which still reaches under the margins

The user then decided that the 3D waterfall's frame crops the chart, while the picture itself may stay larger than the
plot box, so that the slices past the front sink out behind the box's edges rather than vanish at once; this overrides
the look of case B in Section 142.4. Nothing of the picture is drawn in the margins any more, and the picture keeps
the margins' extra pixels.

**The frame crops.** `draw` in `waterfall.js` copies only the plot area's part of the picture, $W$ by $H$ device pixels
from $(L, 0)$, into the plot area, by `drawImage` with a source rectangle. The margins left of the box and below it show
their own background, with the level scale and the frequency labels and nothing behind them, and a slice past the front
is cut at the box's lower and left edges as it sinks out. The zoom spectrum window's 3D view, whose picture is its plot
area, draws as before.

**The picture stays larger.** `Wf3d.geometry` still gives the picture the margins $L$ and $B$, and `Wf3d.spill` keeps
the places past the front through them, Eq. (369) with the margins as in Section 142.4, so that a slice is kept for a
while after it has left the box, and a plot made larger again shows the slices kept. The extra pixels cost their share
of each shift and slice: at the render check's window the picture is $(908 + 64) \times (770 + 30) = 777\,600$ device
pixels against the box's $908 \times 770 = 699\,160$, 11 % more.

**A slice that could still show is one in the box.** `Wf3d.shown`, against which the reports of case C count the slices
dropped, now takes the box alone, the bounds of Section 142.3: the $j$-th place past the front can show while
$j\,\Delta y < h_s + 1 + w/2$ and $j\,\Delta x < M_w + \max(0, (w - 1)/2)$. A slice past the box but inside the picture
is kept and is not counted as one that could show. In the page check's window, a plot of 784 by 472 device pixels with
20 slices keeps 47 slices, of which 43 can show in the box; made 2352 px high for a while, it keeps 44, so that the next
slice drops 4, all of them past the 43 that can show, and nothing is reported. Made 80 px high instead, its steps are 1
px, 65 slices can show and 95 are kept; back at 472 px it keeps 47, and the next slice reports the
$\min(96, 65) - 47 = 18$ that could show.

**Checks.** `frontend/checks/waterfall_page_check.js` passes its 143 checks: the picture's plot-area part copied into
the plot area and nothing into the margins, `Wf3d.shown` with the box's bounds, the taller plot that drops slices past
the box unreported, and the low plot whose return reports 18. `frontend/checks/waterfall_render_check.py` passes, and
its screenshot shows the margins clear. Its check of the window opened from the main page now takes 60 to 72 slices
after the 72 rows: the window asks for the main page's kept rows when it opens and again with each hello, once a
second, until the main page has rows, and the answer rebuilds the stack from at most 60 of them, so the count depends
on where that hello falls among the rows; the check had asked for exactly 60, which held only when the hello came after
the last row, and failed twice in a row on a busy computer, with 64 and 72 slices.
