### 170.11 A picture being saved shows nothing until it is done

The user suggested that a picture whose saving has started and not finished show it on the page, perhaps in the
right-click menu, so that a weak computer's wait reads as work and not as a click lost. The menu already shows its
first step: a right-click opens it at once with its three buttons disabled and the line "Taking the picture…" until the
picture is composed (`open` in `frontend/web/capture.js`). The step after a click on one of its buttons shows nothing.
`act` makes the PNG (`pngOf`: the browser's `toBlob`, then the page's own text chunks of 170.9) and hands it on, as a
download, to the clipboard or to the gateway's upload into the data folder (`POST /api/data/upload`), and only then
writes the outcome on the line. Meanwhile the line keeps the file's name and the buttons stay enabled.

**What takes the time.** The browser makes the PNG without blocking the page; its time grows with the picture's
pixels, the panel's size at the display's density, and the steps after it wait for the page's thread, which a weak
computer's live plots keep busy. The upload adds the gateway's round trip and its writing of the file. None of these
times was measured here. Three things can go wrong meanwhile. A second click on a button starts a second save of the
same picture. A right-click on a plot opens the menu for a new picture, and the first save's outcome, written later,
lands on the new picture's line. A click elsewhere, Escape or the window losing its focus closes the menu, and the
save ends unseen.

**The cases.** In each, a click on a button while a save works is refused, its buttons being disabled, and a save's
outcome is written only while its own picture is the menu's, as `open` already guards its picture with a counter.

- *A, the line says it.* On a click the three buttons are disabled, the line reads "Saving the picture…", "Copying the
  picture…" or "Saving to the data folder…", and the menu shows the waiting cursor. The outcome then replaces it as
  now, and the buttons come back. The line keeps its fixed room, 32 pixels high in a menu 260 pixels wide, so nothing
  moves. A text that stays the same for seconds may still read as stuck.
- *B, A with a bar that moves.* The browser's own progress bar without a value, as the FRA page's free run shows it,
  in a row of its own under the line. The menu always keeps that row, empty when nothing is saved, so that its height
  never changes. A bar that moves shows that work goes on while the text stays the same. Where the save takes only a
  moment, the bar would flash; it can appear only after a delay, a setting for the user, of which three cases stand
  out: 0 ms, so that every save shows it, a fast computer's as a flash; about 300 ms, so that a fast save shows only
  the text; or about 1 s, so that only a slow save shows it.
- *C, A or B, with the menu kept open until the save ends.* A click elsewhere, Escape or the focus leaving the window
  would not close the menu while a save works, or would close it when the save ends. The indicator and the outcome
  are then always seen, but for those seconds the menu cannot be put away and covers part of the plot.
- *D, a mark on the plot itself.* A small label, such as "Saving the picture…", laid over a corner of the plot's
  canvas, kept until the save ends even when the menu is closed. It takes no room, so nothing moves, and it stays out
  of any picture, which copies the canvases and the cursor's lines alone. It covers a little of the plot meanwhile, and
  every page's plots would need a corner that hides nothing of importance.

Status: for the user to choose a case, and with B or C the bar's delay; nothing is built yet.
