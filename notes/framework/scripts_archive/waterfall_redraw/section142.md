## 142. The 3D waterfall's pile at the bottom left lost during a run: what the code does

The user reported that during a run the pile of slices at the bottom left of the 3D waterfall can still be cleared at
once, old slices dropped instead of sinking on out of the picture as Section 80.8 made them. The program being in use,
the cause was sought by reading the code. A reproduction in a headless browser was started and stopped at the user's
word, without a result.

### 142.1 In a steady run every repaint keeps the pile

A new slice (`addSlice`, `waterfall.js`) trims the slices held to `keepCount()`, the larger of $N$ and
$i_0 + n + j_\mathrm{max}$, with $j_\mathrm{max}$ of Eq. 369 for the plot's geometry at that moment, and then shifts
the picture. A repaint (`repaint`) draws $\min(\text{held} - i_0,\ n + j_\mathrm{max})$ slices, the stack and the
places past its front, where the shift has them, so it draws the same slices from the same count. The repaints of a
run are the one 1 s after the slices stop, those after a change of the main page's context (its level offset, unit,
frequencies or hold), and those after a change of a setting. Each therefore draws the pile that the shift shows.

Nothing else in the window paints over the pile or empties the stack while the window's size and the settings stay as
they are. The floor and the labels draw only lines and text (`Wf3d.drawFloor`, `Wf3d.drawLabels`). The side panel's
lines keep a fixed height and do not wrap. The spectrogram's row interval, which the window compares exactly, is fixed
with the spectrogram's settings: `spectrogram_row_interval` (`processing.cpp`) takes the averaging count from the rate
and the hop when the spectrogram is set up.

### 142.2 What drops the pile

- **A smaller plot for a while.** The count kept follows the plot's size at each new slice. While the plot is smaller,
  after a resize of the window or a change of the page's layout, `keepCount()` can be lower, and the slices beyond it
  are dropped for good. Once the plot is back at its size, the repaint draws only those kept, so the oldest part of the
  pile is gone at once. Eq. 369's two limits move apart with the size: a lower plot gives a smaller step $\Delta y$ and
  so more places past the front, while a narrower one gives a shorter front slice $M_w$ and so fewer. A canvas without
  a box, which `Plot.resize` (`plot.js`) takes as one pixel, gives $W = H = 2$ and a count kept of $N + 2$: the whole
  pile goes.
- **A stack rebuilt from the main page's rows.** The answer to the window's request (`wantHistory`) holds at most $N$
  slices and starts without a pile (Section 80.8). The window asks when it opens and when the rows per slice or the
  count of slices change; the main page answers once it holds rows (`sg.count`, `app.js`), so a window opened before
  any row is answered in the first second of the run.
- **Rows of other settings.** A change of the bins, the bin width, the row interval or the channel starts the stack
  again (`sameSource`), the whole stack and its pile at once, and the main page's spectrogram starts again with it.

The zoom spectrum window's 3D view takes its slices from the rows it keeps, 400 at most, at each repaint
(`slices3d`, `zoomspectrum.js`), so a smaller plot for a while costs it nothing. Its rows start again when the gateway
sends its kept rows, as after a reconnection, or when the zoom starts again.

What the user saw at the moment of the loss decides which of these it is.
