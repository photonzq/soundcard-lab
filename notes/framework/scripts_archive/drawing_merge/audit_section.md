## Audit before the merge into main

The user asked for an audit of `drawing-optimization` before its merge into main. The branch's fifteen commits,
`4abad646` to `2a54d081` on `852d97f5`, change sixteen files: the pages' drawing code, six checks and this note. The
audit read every change against the code it replaces and found no defect, and the merge with main at `8a355c19` has no
conflict. It checked the following points.

- The spectrum's column runs (`spectrumWindow`, `spectrumColumns`, `spectrumEnvelope`) reproduce `spectrumPath`: the
  same inclusive limits at both edges, the same interpolation at the left edge with both neighbours converted first,
  the same split of a column at a gap, and the same order of each column's highest and lowest value. The map's key
  holds everything `X` reads (the number of bins, the first frequency, the spacing, both limits, linear or log, the
  CSS width, home or zoom), and a row's reduction is kept for one frame, one gain of the signed cross row and one
  choice of gaps. Offsets and units apply when drawing, through `Yof`, so they need no key.
- Linear Auto's home maxima stay on the frame object, keyed by the home range, so a peak outside the zoom still sets
  Top; visibility, units and offsets apply after the cache.
- The scope's reconstruction grids live on each wide frame object, whose samples never change, within 32 MiB per frame.
  The reused scratch arrays never alias a stage's input with its output, and the final grid is never a scratch array.
  The zoomed sample range starts minimum-maximum pairs at an even index and pads the view by six CSS pixels, with one
  sample more on the left and two on the right.
- The Lock-in strip's shared columns and breaks depend on the frames' times alone: each frame's index, column and break
  are recorded before the only skip that depends on a line's value.
- The X–Y samples, their bounds and their statistics are used only within one draw, so reusing their storage for the
  next trace cannot change a picture that is still held.
- The FRA cursor's bisection returns the scan's index on a strictly increasing positive grid, a tie going to the earlier
  point as before, and falls back to the scan on any other grid. The order check is kept per grid array, and every
  result arrives as a parsed message with arrays of its own. A cursor request replays a prepared plot only when no
  ordinary request for that plot is due and its result has not changed.
- The scheduler marks whatever names it is given, so `band`, `scope-cursor` and `spectrum-cursor` reach the draw
  callback. The band readout covers every channel of the frame whatever the spectrum's ticks, so the narrower requests
  of those ticks lose no update. Skipping a canvas dimension that does not change keeps the context, and `resize` still
  paints the backdrop over the whole canvas.

All 33 Node page checks pass on the merged pages. The headless render checks, the builds and a live run were not
repeated for the merge.
