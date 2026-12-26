### 156.18 What the spectrogram does while its window is hidden

The user asked whether the WebGL drawing pauses while the spectrogram's window is minimized, and whether it should. The
answer below was read from the code and from the browser's documentation; nothing was run for it.

**The drawing pauses.** Every draw of the main page's plots and of the 3D window is asked for through
`ScmDisplay.scheduler` (`display.js`), which draws in an animation frame, and a browser gives a hidden page no animation
frames. Hidden generally means that another tab is active or that the window is minimized, and a browser may also count
a page as hidden whenever none of it can be seen (Archibald, "Heavy throttling of chained JS timers beginning in Chrome
88", Chrome for Developers blog, https://developer.chrome.com/blog/timer-throttling-in-chrome-88). While the main
page is hidden, `drawSpectrogram` therefore does not run, and `glArea.flush()` neither
uploads a row nor draws. The first frame after the page shows again uploads every slot that changed meanwhile, at most
`cap` rows in one or two `texSubImage2D` calls, and draws once. The 3D window behaves in the same way: its draws wait
for a frame, and the slices that came meanwhile are uploaded at its next draw (`wf3dgl.js`).

**The rows do not pause.** The spectrogram's rows are asked for with the tab hidden too (`sendViews`), since they build
the picture that shows when the tab returns. Each row that arrives is still reduced into its slot of the texture's store
at once: `sgAddRows` reduces a row when `sg.key` is set and `sgramPlot.visible` holds, and `visible` is the canvas's
place in the layout (`offsetParent`), which a hidden page keeps. The 3D window likewise reduces each slice into its
ring's store as it arrives (`glAdd`). In Section 156.17's run before the change, a row cost
$t_\mathrm{row} \le 15.5\ \mu\mathrm{s}$ with WebGL and $t_\mathrm{row} \le 52.7\ \mu\mathrm{s}$ in 2D. At the row
limit's highest rate, $R = 100$ rows a second (Section 156.8), the hidden page thus spends the fraction
$f = t_\mathrm{row} R$ of a core on the rows, apart from receiving them: with WebGL
$f = 15.5\ \mu\mathrm{s} \times 100\ \mathrm{s}^{-1} = 1.55\ \mathrm{ms}\ \mathrm{s}^{-1} = 0.16\ \%$, and in 2D
$f = 52.7\ \mu\mathrm{s} \times 100\ \mathrm{s}^{-1} = 5.27\ \mathrm{ms}\ \mathrm{s}^{-1} = 0.53\ \%$.

**Two ways for the rows while the page is hidden.** Neither is chosen; the cost either way is small.

- *As it is.* Each row is reduced as it comes. The hidden page pays the fraction $f$ above, and the first frame after
  it returns shows the newest picture at once.
- *Kept only while hidden.* `sgAddRows` would count a hidden page as not painting (`!document.hidden` added to its
  condition), so that a row is only kept with its largest level, and the first draw after the page returns reduces
  every kept row again, as after a change of the frequency axis. This saves the fraction $f$ and costs one longer draw
  on return, $T = N t_\mathrm{row}$ for $N$ kept rows. For the $N = 938$ rows of `sgram_gl_render_check.py`,
  $T = 938 \times 15.5\ \mu\mathrm{s} = 14.5\ \mathrm{ms}$ with WebGL; in 2D the same check measured 21.2 ms for
  colouring those 938 rows again. The 3D window would need the same change in `glAdd` to save its share.

**A gap that the 3D window may show after five minutes minimized.** The main page counts the 3D window as open for 3 s
after its last hello (`wfOpen`), and the window says hello from a `setInterval` of one second (`waterfall.js`). Under
Chrome's intensive throttling, which applies when a page has been hidden for more than five minutes, has been silent for
at least 30 s, uses no WebRTC and the timer's chain count is 5 or more, the browser checks such timers once a minute;
with `setInterval`, each iteration is part of the chain (Archibald, as above). Edge is built on the same engine; whether
it keeps these rules unchanged was not checked. A 3D window minimized for longer than five minutes would then say hello
once a minute, and the main page would count it as closed for about 57 s of each minute. Meanwhile it would hand the
window no rows (`forwardWaterfall`), and with the main spectrogram unticked it would ask the gateway for none
(`sendViews`), the views changing twice a minute. The window asks for the rows the main page keeps only when it opens or
when one of its settings changes (`wantHistory`), so the rows missed would not come back when it shows again. A proposal
on blink-dev would shorten the five minutes to 10 s for a page fully loaded when hidden ("Intent to Ship: Quick
intensive timer throttling of loaded background pages", 8 November 2022,
https://groups.google.com/a/chromium.org/g/blink-dev/c/5SZB2CFFGqE, planned for Chrome 109); whether it shipped was not
found. The X–Y window counts as open by the same 3 s rule (`xyOpen`) and says hello from a timer of its own (`xy.js`),
so it may meet the same gap. This follows from the code and the article; it has not been seen in use.

Two ways to close the gap, also not chosen:

- *The window says when it is hidden.* The window would post a message on `visibilitychange`, an event that these
  rules do not slow, and the main page would count a hidden window as open until it closes (`wfWin.closed`) or says
  goodbye, so that the rows keep going to it.
- *The window asks again on return.* When it shows again, the window would ask for the rows it missed from those the
  main page keeps (`wantHistory("more")`). With the main spectrogram unticked, the main page would not have kept them
  either, so this closes the gap only while the spectrogram is shown.

**Detecting a hidden window, and what each window could stop.** The user chose that the 3D window should say when it
is hidden, and asked whether the drawing could detect by itself that it is hidden and stop. Every page can:
`document.hidden` says whether the page is hidden, and the `visibilitychange` event fires when that changes. An event is
not a timer, so the throttling above does not hold it back. The drawing already stops, as said above. What a page can
stop besides is the work done for a picture that nobody sees; what it must not stop is what builds a picture that shows
later. Reading the code for this found that the X–Y window's colour grading would also go with the gap. When the main
page counts the X–Y window as closed (`xyOpen` false), `xyCheck` turns the engine's grading off (`xyGradeTake(null)`).
A minimized X–Y window would therefore lose its graded picture once the gap begins, and the grading would start again
from nothing at each hello, once a minute. Like the gap itself, this follows from the code and has not been seen in use.

For each window:

- *The main page's spectrogram.* Its rows build the picture, so they keep coming. It can stop reducing each row into
  the texture's store while hidden (the second of the two ways for the rows above): `sgAddRows` would keep the row and
  its largest level only, and the first draw after the page returns would reduce every kept row again, about 14.5 ms
  for 938 rows with WebGL.
- *The 3D window.* Its slices build its stack, so they too must keep coming while it is hidden, and the main page must
  know that a hidden window is still open. Either the window posts a message on `visibilitychange`, as the user chose,
  or the main page reads the window's `document.hidden` itself, which it may since the window has the page's origin, and
  no message is added. Either way the main page counts a hidden window as open until it closes (`wfWin.closed`) or says
  goodbye, without the 3 s rule, and the window says hello at once when it shows again. The window could then stop
  reducing each slice into its ring's store (`glAdd`): while hidden it would keep the slices only and empty
  `glState.key`, so that the first draw after it returns refills the ring from the slices kept (`glFill`). In 2D the
  slices drawn behind the picture as they come (`Wf3d.drawBehind`) would likewise wait for one repaint on return.
- *The X–Y window.* It draws only the newest trace and the newest graded picture, so when hidden it needs neither.
  While it is hidden the main page could stop handing them to it and, with its tab hidden or its scope unticked,
  stop asking the gateway for the traces, as it already does for its own scope while hidden (`sendViews`). The window
  would still count as open, so that the engine's grading stays on and keeps building the picture. When the window
  shows again it says hello at once, and the main page hands it the newest trace and asks the gateway again, which
  sends each view's newest frame at once.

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
