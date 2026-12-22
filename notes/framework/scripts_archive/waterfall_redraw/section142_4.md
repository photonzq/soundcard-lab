### 142.4 As the user chose: the picture under the margins, and a drop of slices that could still show reported

The user chose case B with case C. The picture now covers the margins left of the plot box and below it, and the
window reports any drop of slices that could still show other than by the drain or the user's own action. Nothing else
of the window changed, and the zoom spectrum window's 3D view, which shares `wf3d.js`, draws as before.

**The picture under the margins (case B).** `Wf3d.geometry` takes the margins that the picture also covers, as
`{l, b}` in CSS px, and gives them in device pixels, $L = \mathrm{round}(64\,\rho)$ and $B = \mathrm{round}(30\,\rho)$
with $\rho$ the pixel ratio, together with the picture's size, $W + L$ by $H + B$. The plot area lies at $x = L$ in the
picture, so `drawSlice` draws each slice $L$ further right, and the window draws the picture from the left margin's
outer edge, $m_l - L/\rho = 0$, down to the lower margin's, then the floor's labels, the level scale, the times and the
frame over it. `Wf3d.spill` is Eq. (369) with $h_s + w + B$ in place of $h_s + w$ and $M_w + L$ in place of $M_w$, and
`Wf3d.shown` the last place that can show, with the bounds of Section 142.3 widened the same way. With the default
settings on the 1200 by 600 px canvas of Section 142.3, the window keeps
$j_\mathrm{max} = \min(\lceil (304 + 1 + 30)/4 \rceil, \lceil (828 + 64)/4 \rceil) = 84$ places past the front, 144
slices in all, and a slice goes on sinking through the lower margin's 30 px before it is dropped. The zoom spectrum
window passes no margins, so its $L$ and $B$ are 0 and its picture stays its plot area. A plot that loses its box for a
while, which `Plot.resize` takes as $W = H = 2$ (Section 142.2), now keeps
$\lceil (h_s + w + B)/\Delta y \rceil = \lceil (1 + 1 + 30)/1 \rceil = 32$ places past the front at a pixel ratio of 1,
where it kept 2, of the 84 the full plot keeps.

**Slices dropped while they could still show (case C).** After each new slice and each change of its settings, the
window notes the geometry it keeps the slices with (`noteKept`): the index up to which the slices held can show,
$i_0 + n$ plus `Wf3d.shown`, the count kept and the plot's size in device pixels. Three paths report a drop
(`reportDrop`):

- **A count kept that fell.** A new slice that finds the count kept lower than at the last slice reports the slices
  dropped beyond the one the drain takes that could show in the earlier geometry, with both counts and both sizes.
- **The answer to the window's opening request.** The answer holds at most $N$ slices, so the slices held that could
  show beyond the answer's count are reported; the answers to the requests that the user's own settings make (One slice
  every, Slices) are not.
- **Rows of other settings.** Every slice held that could show is reported, with what changed: the FFT length, the bin
  width, the row interval or the input.

Each report is written once to the browser's console after "3D waterfall: " and kept on the side panel's message line
(two lines, the whole text in its tooltip) with the time of day, for example "18:28:30: 2 slices that could still show
dropped: the slices kept fell from 47 to 44, the plot being 784 × 2352 px, not 784 × 472 px." The note about the main
page takes the line first, and Clear empties it. The drain past the margins' outer edges, Clear and the window's own
settings say nothing.

**Checks.** `waterfall_page_check.js` passes its 134 checks. They cover the picture's size and place, each slice $L$
further right, the labels and the frame drawn after the picture, and Eq. (369) and `Wf3d.shown` with the margins. They
also cover the reports: a full pile drained by 9 slices reports nothing; a plot 2352 px high for one slice reports 2
slices once (the count kept falling from 47 to 44), and nothing more once the plot is back at its size; Height 30 %
drops slices unreported; the answer to the user's own request is unreported; rows of input 2 report the 4 slices of
input 1; the answer to the opening request reports 11 of 31 slices; and Clear empties the line.
`zoomspectrum_page_check.js` (117 checks), `fra_page_check.js` (373) and `replies_check.js` (57) pass with the shared
`wf3d.js`. `waterfall_render_check.py`, which draws the window in a headless browser, was not run while the program is
in use, as the user asked for static inspection then; the window has not been seen in a browser with this change.
