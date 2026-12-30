### 99.19 The Centre and the demodulators the zoom leaves on (the user's reports)

The user reported two things about the zoom window and the demodulator it taps.

**The Centre does not follow the chosen demodulator.** The user asked that the window's Centre take the chosen
demodulator's centre frequency when the Demodulator changes, from 1 to 2 for instance, and when the window first
opens, if that demodulator is already there; setting a demodulator's frequency from the Zoom panel is to stay as it is.
As built (`frontend/web/zoomspectrum.js`), the Centre (Hz) box keeps its own value, 1000 Hz at first and kept across
reloads, and nothing sets it from a demodulator. A change of the Demodulator while the zoom runs calls `start`, which
sets the newly chosen demodulator's reference from the Centre: with Typed, the box's centre over that demodulator's
harmonic, so that demodulator 2 is retuned to demodulator 1's centre. The Lock-in page's link (`?demod=N`) chooses the
demodulator before the window's first state arrives, so that it starts nothing, but the box still shows the window's
own centre, which the next Start gives that demodulator.

The state always holds eight demodulator records (`state.lockin.demods`; interfaces.md, Section 8), an untouched one
an oscillator at 1000 Hz, harmonic 1, off. Asked what makes a demodulator already there, the user answered that only
those that are on, as the Lock-in page shows them, are there. Asked about a demodulator on a generator tone or a PLL,
which has no fixed frequency, the user answered that the box show "PLL 2" in place of a frequency and that the
frequency editor be disabled then. So the window is to work as follows. When the Demodulator changes, by the list, the
address or the state, and once when the window's first state arrives, a demodulator that is on gives the box its
centre: an oscillator's frequency times the harmonic. For one on a tone or a PLL, the box is emptied and disabled with
"Tone 3" or "PLL 2" as its placeholder, and Start keeps that reference. A demodulator that is off leaves the box as it
was, for Start to set it on at that centre. Nothing is changed while the box has the focus.

**Demodulators the zoom switched on keep running.** The user then saw demodulators that nothing uses still running.
The cause, read from the code: Start sends the Lock-in page's own message before the zoom's, and for a demodulator that
is off it is `set`, which switches it on (`start`; `gateway/src/lockin.cpp` stores `on`). The zoom's Off
(`zoom_handle` in `gateway/src/zoom.cpp`, action `off`) sends `CMD_ZOOM_OFF` alone, and a Single's end switches the zoom
off the same way. A change of the Demodulator while the zoom runs switches the new one on and leaves the one before as
it was. Nothing switches off a demodulator the zoom switched on, so every demodulator the zoom has been on stays on,
computed by the engine and marked "(on)" on the Lock-in page, until it is switched off there. Three cases stand out:

- *F1, the zoom gives back what it switched on.* The window's `lockin` message says that it comes from the zoom. The
  gateway marks a demodulator that such a message switches on as the zoom's, and switches it off, its settings kept as
  an Off keeps them, when the zoom leaves it: at Off, at a Single's end, or when the zoom moves to another
  demodulator. A demodulator that was on before stays on, and one the Lock-in page sets meanwhile becomes the user's
  and stays on. The mark is not kept across a restart of the gateway.
- *F2, at the zoom's end only.* As F1, but a demodulator is switched off only when the zoom goes off, not when it moves
  to another, so that moving back and forth keeps them all on until Off.
- *F3, never switched on.* Start refuses a demodulator that is off ("Demodulator 2 is off: switch it on on the Lock-in
  page first"), and the zoom switches nothing on or off.

Status: the Centre as the user answered; for the demodulators, the user chooses a case. Nothing is built yet.
