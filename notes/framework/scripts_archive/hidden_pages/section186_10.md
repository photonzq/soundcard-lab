### 186.10 The way H2 as built: a hidden main page asks for no spectrogram rows unless the 3D window is open

The user chose the way H2 of 186.5. `sendViews` (`frontend/web/app.js`) now asks for the spectrogram's rows only while
the tab is shown with the spectrogram ticked, or while the 3D window is open. A hidden main page therefore takes no
rows unless the 3D window is open, whether that window is shown or hidden, as Section 156.18 chose for it. Two choices
are left to the user: whether a hidden 3D window should pause the rows too, and whether the Lock-in and Meters pages,
which keep taking their streams, should pause them as well. When the tab shows again, the page asks for the rows
again; the gateway flags the first of them (the way G2), and the page reads the gap's length from their times (G3),
which is the time the tab was hidden, give or take a row and the time the `views` message takes.

What else follows from it:

- The gateway makes no rows while no page asks for them (`main_read` in `gateway/src/main_page.cpp`), so with only a
  hidden main page open it is also spared the spectrogram's transforms.
- The readout keeps coming, so the page's stale marker (`checkStale`), which follows the readout, says nothing of the
  pause.
- A background being measured from the spectrogram's rows (Section 172) waits while the tab is hidden and goes on when
  it shows, since it counts each row's own interval (`bgFeedRow`).

A finding that H2 does not touch: a background measured from the spectrum counts the wall-clock time since the frame
before (`bgFeedSpectrum`, which hands `BgSub.feed` the time since the last frame), and the spectrum is already not sent
to a hidden tab. A spectrum measurement that spans a hidden tab therefore counts the hidden time as covered, and it may
end at the first frame after the return, averaged over fewer frames than its length asks. Two ways are open: each
frame counted for at most a few frame intervals, or the measurement started again when the tab hides. Neither is
chosen, and nothing is changed here.

The checks. `page_logic_check.js` now expects a hidden tab with the spectrogram ticked and no 3D window open to ask for
no spectrogram rows, and to ask for them again when it shows. It gains a check that a hidden tab still asks for them
while the 3D window is open. All its checks passed; no render check hides a page. `interfaces.md` (Section 8's
`views` and Section 9.14) and the manual's Chapter 5 say the same. Not tried in use.
