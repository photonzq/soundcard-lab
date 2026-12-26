
**What was built.** The user chose that each window says when it is hidden, that the work for a picture nobody sees
stops while it is hidden and is done at the first draw after it shows again, and that the X–Y window is mended too.

- *The hellos.* `waterfall.js` and `xy.js` add `hidden` (`document.hidden`) to their hellos and send one at once on
  `visibilitychange`. The main page keeps the field (`wfHidden`, `xyHidden`): `wfOpen` and `xyOpen` hold for a window
  that is not closed and whose last hello is less than 3 s old or said `hidden`. A goodbye, a window found gone and a
  window newly opened clear it.
- *The main page's spectrogram.* `sgAddRows` reduces a row only while `document.hidden` is false. Otherwise it keeps the
  row with its largest level, empties `sg.key` and marks the WebGL store stale, so that the first draw after the tab
  shows again reduces every kept row.
- *The 3D window.* While it is hidden, `addSlices` keeps the slices that come, empties the ring's key (`glState.key`)
  and marks the picture to be drawn whole (`repaintDue`), so that its first draw after it shows again refills the ring
  (`glFill`), or in 2D draws the picture again. The main page still hands it every frame of rows.
- *The X–Y window.* `xyShown`, open and not hidden, decides the traces and pictures handed to the window (`forwardXY`,
  `postXYPicture`) and the views asked for on its account (`scope`, `xy_persist`). `xyCheck` sends the views again when
  the window hides or shows, and the scope's settings only when it opens or goes, so that its points stay those it
  needs and the first trace on its return can be drawn; its grading goes off only when the window goes. A hello that
  finds the window, or says that it shows again, posts the newest trace at once, and the gateway sends the newest
  picture at once, as for any view newly asked for (interfaces.md, Section 8).
- *The contract.* interfaces.md says the same in Section 8 (`views`), 9.14 (the spectrogram's picture), 33.2 (the X–Y
  window's messages) and 35.2 (the 3D window's).

**What the checks found.** The 32 page checks in Node pass. `page_logic_check.js` gains 11 checks: with the tab hidden
a row is kept with its largest level ($-30$ dBFS) but not reduced, and the next draw reduces every kept row; an X–Y
window that said it is hidden still counts as open after a minute without a hello, keeps its grading and its points,
is handed no trace, and with the scope unticked neither the traces nor its picture are asked for; shown again, both
are asked for and the newest trace is posted at once; a hidden 3D window still has the rows asked for and handed to it
after a minute without a hello. `waterfall_page_check.js` gains 6: a hello goes at once when the window hides and when
it shows, saying which; a slice that comes while hidden is kept ($-33.25$ dB) and nothing is drawn behind the picture;
the first draw after it shows draws the picture whole, and the next slice is drawn behind it as before. Before this
change the minute without a hello would have made both windows count as closed. The render checks in a headless Edge
pass as before: the spectrogram by WebGL (`sgram_gl_render_check.py`, 20 checks), the 3D window by WebGL
(`wf_gl_render_check.py`, 37) and in 2D (`waterfall_render_check.py`, 22). A window minimized in a browser was not
tried; the throttling would need it hidden for five minutes.
