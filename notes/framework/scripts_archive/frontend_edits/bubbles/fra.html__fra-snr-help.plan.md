**The FRA page's SNR note** (`fra-snr-help`). It was one paragraph of 3581 characters with 39 equations. It now opens
with the definition and has six heads: what the SNR means for the gain and the phase, and one for each way it is
estimated, stepped sine, periodic noise and MLS, sweeps, External trigger, and the gated response they share. The facts
are the same; the stepped sine's estimate, one equation too wide for the bubble, is written on two lines, so that 38 of
the 39 old equations are kept and two new ones added. Its text is 1413 px tall and scrolls; nothing runs past its width.
`bubble_tool.py` now joins a number and its unit, and the groups of a number such as 36 860, with no-break spaces
outside the equations, so that no line ends between them. `fra_page_check.js` and `info_icons_check.js` pass.
