### 186.9 The ways G2 and G3 as built: the first rows after any pause flagged, and each gap's length from the rows' times

The user supported building G2 and G3 of 186.6 (186.8). Both are built as 186.6 sets them out, with one narrowing.

- *G2, in the gateway.* A page's queue starts with its gap flag set (`sq_init` in `gateway/src/server.cpp`), and
  `set_page_views` sets it again (`sq_rows_again`), under the page's lock inside the pages' lock, as `deliver` takes
  them, when a page's views add the spectrogram. The first rows of a new connection, and the first after a page asks
  for the rows again, therefore carry the break flag, in a copy for that page. The join after a new connection gets its
  tick whether or not another page kept the rows coming, and so would the join after a hidden page asks again under
  the way H2 of 186.5, if that is built.
- *G3, in the main page.* `sgAddRows` (`frontend/web/app.js`) reads each message's `time0` and keeps the time of the
  newest row (`sg.lastT`). Where a message's first row lies more than half a row interval after the time that follows
  on, Eq. 589 with $g > \Delta t / 2$, the page sets the first row's flag in the message itself, which the 3D window
  then takes with it (`forwardWaterfall`), and keeps $g$ with the row (`sg.gaps`). The spectrogram's cursor readout
  gives the gap of the flagged row nearest to the pointer within 4 pixels of the time axis (`sgGapNear`): "gap 12.5 s",
  or "break" where no length is known. After a break inside a message, whose rows' times are then not known, the page
  takes the next message's time as it comes and marks nothing there, as 186.6 says.
- *The narrowing.* As built, only a time later than the one that follows on marks a gap. A time that goes back, which
  186.6 counted as well ($|g|$ in Eq. 589), only sets the time that the next message follows on from. A time goes back
  only at a new stream, whose first row the gateway's spectrogram flags itself (`sgram_setup` in
  `gateway/src/processing.cpp` sets `after_break`), so no break goes unmarked, and the made-up messages of the check
  programs, which repeat one time or leave it at zero, draw as they did.

The checks. `queue_check` gains section 13 with 6 checks: a new queue's first row flagged once and in a copy, rows
that follow on not flagged, the first rows after the page asks again flagged once, and the flag waiting for the next
rows while other messages go first. Its check 5 now expects the first row flagged and no other, and checks 6 and 12
start from a queue that has sent rows, so that they test only what drops flag; 139 checks in all.
`page_logic_check.js` gains 15 checks of G3: the first message after a reset, a message that follows on, a gap of
12.5 s flagged with its length and in the message, a break inside a message with the time after it unknown, the next
message, a time that goes back, and the readout on the gap, on the break, and three rows from the gap with a reach of
one row and of four. On Windows the build gave 0 compiler warnings, and `queue_check` (139 checks), `main_check`
(1077), `remote_check` (83), `page_logic_check.js`, `sgram_gl_render_check.py`, `waterfall_render_check.py` and
`plot_readouts_render_check.py` passed. The full run of the checks was left for later, since two copies of the
program were running and three checks need their instance names free. `interfaces.md`, Section 8.11, and the manual's
Chapter 5 say the same. Not tried in use: a page frozen by a browser, or connected again, while the program runs.
