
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
