**The user's choice: keep the cap.** Asked what a note still too tall should do, the user answered "Keep scrolling":
every bubble stays at most 400 px tall, a long note scrolls inside it under its heads, and the plot it explains stays
in view. The rewrites therefore go on in the same form, one bubble at a time down Table 314, each committed on its own.

**Equations wider than a bubble.** `bubble_render.py` now also measures how far a bubble's text runs past its width.
Four bubbles hold an equation wider than the bubble, so that a horizontal scrollbar shows: `fra-snr-help` by 6 px,
`fra-room-help` by 87 px, `sw-p-imd-help` by 28 px and `mt-hist-help` by 191 px. Each is mended in its own rewrite.

**The main page's cross row note** (`cross-help`). It was one paragraph of 4669 characters with 66 equations. It now has
an opening line and four heads: the frames, Real part and Magnitude, the two correlations, and the line under the plot.
The facts are the same; the parabola's three results, one equation too wide for the bubble, are written on two lines,
so that 65 of the 66 old equations are kept and two new ones added. Its text is 1484 px tall and scrolls; nothing runs
past its width. `page_logic_check.js`, `info_icons_check.js` and `header_check.js` pass.
