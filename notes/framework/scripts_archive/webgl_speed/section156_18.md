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
