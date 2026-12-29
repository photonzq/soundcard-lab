### 176.8 The user's choices

On 2026-12-29 the user chose, on 176.7's questions: the FRA page, with both forms, running free and a record per hit
(Figures 508 and 509); entering the mode by unticking every output, the user's own proposal, rather than a method of
its own (Figure 511), with the Minimum dwell setting the segment's length; the SNR row filled from the right side of
Eq. 575, the SNR of the averaged estimate; and the manual's description when the mode is built, in Chapters 9 and 23.
Nothing is built yet.

**What unticking asks of the build.** Five places refuse an empty output mask today, and each must take it: the FRA
page's tick boxes (`frontend/web/fra.js`, line 418); the generator page's crossing boxes for the FRA stimulus, which
keep "at least one output" (`frontend/web/generator.js`, lines 1058 to 1062); the gateway's `fra_outputs` message,
which ignores a mask of 0 (`gateway/src/generator.cpp`, line 1705); the gateway's start of a run
(`gateway/src/fra.cpp`, lines 1129 and 1201); and the engine's (`engine/src/fra_run.cpp`, lines 1742 and 1911). The
mask is part of the saved state (`fra_out`), so an empty one comes back after a restart, and the page must say in a
place of its own that no output is ticked and that the run measures external excitation. With no output the run needs
two inputs, since nothing of the program's own is there to divide by, and it refuses one input with that reason. The
fields that act on a stimulus (Stimulus peak, Settle, Automatic refinement, the automatic level, Excite above Stop)
have nothing to act on and are hidden while no output is ticked. The Minimum dwell in milliseconds gives the
segment's frames; the transform takes any length (`engine/src/fft.h`), though the plans measured once per computer
cover powers of two only, so a length rounded to one runs fastest.

**Open for the build.** Three points follow from unticking that the choices leave open; they are the user's when the
mode is built.

- **Which form an empty mask starts.** (a1) The Method decides: the Stepped sine with no output runs free, its band
  from Start and Stop and its segments from the Minimum dwell; the Impulse response with no output takes a record per
  hit with the External trigger's fields (Trigger level, Trigger timeout, Decay tail), whatever its Stimulus list
  shows. (a2) The Stepped sine with no output runs free, and the record per hit is the External trigger itself given a
  count of hits, one as today with its impulse view and more averaged into $H_1$, $H_2$ and $\gamma^2$; it plays
  nothing already, so it needs no unticking, and the Impulse response with no output is refused. Recommended: a2,
  which keeps one way to each form.
- **How a free run ends.** (b1) It runs until stopped, the average growing as the main page's spectrum does with no
  count set; (b2) the Log-spaced points field becomes the count of segments, a field whose name then misleads; (b3) a
  count field shown while no output is ticked. Recommended: b1, with the equivalent count shown as the run goes.
- **The windows' settings.** (c1) Fixed by the program: a Hann window with half a segment's overlap when running
  free, the defaults of SciPy 1.18.1's `welch` and `csd` (`scipy/signal/_spectral_py.py`, lines 515 and 545, 690 and
  718), and for hits a transient window on the force and an exponential one on the response whose lengths follow the
  Decay tail by a rule written down at the build; (c2) fields shown while no output is ticked. Recommended: c1 for the
  free run, and a field for the exponential window's time constant, since a lightly damped structure needs it long
  beside its own decay for Eq. 577's correction to hold (Herlufsen, p. 53).
