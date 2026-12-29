### 176.11 The external mode as built

Both forms of 176.8 are built as 176.9 and 176.10 set them out, on the branch `external-mode`: the engine in 68b7c42c
(the free run) and ac13e7d1 (the hits), the gateway in 6e4e1523, and the pages in fee17cb9. interfaces.md, Section
13.14, gives the interface; this subsection records what was decided at the build, with its reasons, what the build
found, and what the checks give. Nothing here adds a numbered equation, table or figure: Section 177 follows.

**Running free.** The Stepped sine with no output ticked starts command 70 with bit 17 of `iargs[1]` and the delay in
seconds in `args[6]`. `fra_start_free` (`engine/src/fra_run.cpp`) takes the segment as 176.9 set it: the power of two
of frames at or above the Minimum dwell times the rate, at most $2^{18}$, Hann-weighted, half a segment apart, until
the run is stopped. A `StreamReader` in the FRA's own thread reads the input ring (Figure 514), a delay line holds the
reference back by the delay's whole frames, and each pair of frames goes to `xspec_feed`. `xspectrum` gained what
176.9 asked of it: `xspec_break`, which starts a new segment at a piece after a break; the overload level, which leaves
out a segment with either input at or above 0.999 FS and counts it; and `xspec_equivalent`, the equivalent count of
Eq. 578 over runs of segments a hop apart, a break or a segment left out ending a run. The worker publishes into slot
14 about every 0.25 s while anything changed (Figure 517) and its last result before the run's state changes, so that
a gateway that sees the end finds the result.

**A record per hit.** The External trigger with more than one hit starts command 73 as before, with the hits in bits
37 to 52 of `iargs[0]` and $\tau_w$ in `args[7]`. `start_hits` scans the reference input, the force, for the Trigger
level as the single hit does, and `take_record` weights each record and hands it to `xspec_add_record`, which takes a
window for each input and pads the record with zeros (176.3). The run completes at the count asked for.

**Decisions made at the build.** Each was the build's to make or followed from the choices; each can be changed.

- *The slot holds seven rows, not thirteen.* 176.10 sized the slot at 13 rows, 6.82 MB. The engine publishes only the
  rows the external mode has, the frequency, H1's and H2's gain and phase, the coherence and the SNR, and the gateway
  sets the stepped table's other rows to `null` when it sends the result: $7 \times 131\,073 \times 4$ bytes
  $= 3.67$ MB a buffer.
- *The hit count travels in bits 37 to 52, not in the periods' bits 0 to 15.* The gateway fills bits 0 to 15 with the
  Impulse response's Periods averaged, 4 by default, for every stimulus, the External trigger included. A count read
  there would have turned every single hit into four; in bits 37 to 52, which no gateway filled before, an older
  gateway's 0 keeps the single hit.
- *The SNR row uses the equivalent count $M$ for $N$.* That is the user's choice of 176.8, Eq. 575's right side, with
  176.9's count for overlapping segments. 176.2's caution stands: with a random excitation the records' energies vary,
  and the expected error puts $N - 1$ in place of $N$, a difference of $10\log_{10}(N/(N - 1))$, 0.46 dB at $N = 10$ and
  0.04 dB at $N = 100$. The coherence and the SNR are NaN until two segments are averaged, since one segment's
  coherence is 1 whatever the signals. A coherence of 1 reads 200 dB and an SNR below 0.001 reads −30 dB, the bounds of
  the stepped sine's row.
- *A delay that stands for whole frames is taken as such.* The page sends the delay in seconds; $k/f_s$ seconds times
  $f_s$ does not always give $k$ back in double precision. Of the delays of 1 to 1999 frames at 44.1, 48, 96 and 192
  kHz, 628 come back below the whole frame, at most $2.3 \times 10^{-13}$ frames below
  (`scripts_archive/external_mode/check_whole_frame_delays.py`), and 15 frames at 44.1 kHz come back as
  14.999999999999998. A delay within a millionth of a frame below a whole frame is therefore that frame; otherwise the
  delay line would hold one frame less and the phase take out nearly a whole frame, which lowers the coherence by Eq.
  576's $(1 - 1/n_\mathrm{fft})^2$.
- *The free run ends complete at a stop.* 176.9 chose a run that runs until stopped, so Cancel, the urgent stop and a
  stream closing all end it complete with the average so far. An input that delivers nothing for 3 s, the grace of the
  other runs (`read_window`), ends it failed, the average kept. A lost output ends a free run too, as it ends the single
  External trigger, though neither plays on it: the engine stops every FRA run before it closes either stream.
- *Per hit, a stop keeps the hits so far.* With at least one hit averaged it ends the run complete; with none, the run
  is cancelled. The Trigger timeout counts from the start and again from each hit, and with hits averaged it ends the
  run failed with the hits kept.
- *Each input's offset is removed before the windows.* A converter's or a sensor's offset $\delta$ under a window is a
  pulse of the window's shape, which adds to the input's spectrum at the lowest bins; under the exponential window it
  adds $\delta\,\tau_w$ near 0 Hz, 0.6 mFS·s for $\delta = 3$ mFS and $\tau_w = 0.2$ s. The offset is the mean of the
  first half of the 0.1 s lead, where the pulse has not begun (the crossing lies 0.1 s in).
- *The exponential window starts at the crossing.* 176.6 asked for it to scale nothing at the hit: before the crossing
  the response is weighted 1, and from it $e^{-(t - t_c)/\tau_w}$. A pulse that began a few frames before the crossing
  is then weighted 1 there and slightly less over its fall. For the check's half sine of 1 ms crossing its trigger
  level 4 frames in, the measured H1 differs from the window-damped mode by at most 0.30 %, about the pulse's centroid
  after the crossing over $\tau_w$, $0.42\ \mathrm{ms}/0.2\ \mathrm{s} = 0.21$ % at low frequencies.
- *The window's time constant is 0, no window, by default.* The user chose a field for $\tau_w$; 0 adds no damping, and
  the field's information bubble gives a fifth of the Decay tail, $e^{-5} = 0.7$ % at the record's end, as an example.
  A default that follows the Decay tail would be the other case.

**The force window and the second hit, the rule written down at the build.** 176.8 left the force window's length to a
rule written down at the build. The rule follows the measured pulse rather than the Decay tail: the pulse's length
sets the force's band (Herlufsen, p. 50), and the tip and the hammer's mass move that band from beyond 6 kHz down to
about 1 kHz (Fig. 33, p. 51), a pulse several times longer, while a Decay tail is set by the structure's ringing.
With $f[i]$ the force in the trigger's direction, its offset removed, $c$ the crossing's frame and $a$ the trigger
level less the offset:

- the pulse's peak $f_p$ is the largest $f$ from $c$ until $f$ falls below $a$ again, and its end $e$ the first frame
  after the peak at which $f \le f_p/10$; $m = e - c$, at least one frame;
- the window is 1 from $c - m$ to $e + m$, a half cosine over $m$ frames on either side, and 0 beyond. For a symmetric
  pulse whose crossing lies above a tenth of its peak, the rise from a tenth of the peak to the crossing is shorter than
  the fall from the crossing to a tenth, $m$, so the flat part covers the whole pulse with $m$ to spare on its far side;
- a second hit is a frame after the window, from $e + 2m$ on, at which $f$ reaches $a$ again: the record is left out;
- a pulse that does not fall to a tenth of its peak within the record leaves the window 1 everywhere, and no second hit
  is looked for.

For the check's half sine of 48 frames, peak 0.5 FS and trigger level 0.1 FS, $c = 4$, $e = 47$ and $m = 43$ frames from
the pulse's start: the window is flat from frame $-39$ to frame 90 and ends at frame 133, 2.8 ms, and a hit 0.3 s later
is found. The other cases, each a matter of the code: a fixed length after the crossing, such as 20 ms with a 10 ms
taper, simple but wasteful for short pulses and short for the softest tips; a fraction of the Decay tail, as 176.8
first put it; or two fields of the page, the window's start and length, set by the user. The second hit's threshold
could be a fraction of the first peak, say a half, instead of the trigger level, which a ringing force transducer
could cross; after the window the hammer no longer touches the structure, and the force reads its noise.

**What the build found.**

- *176.8 cited SciPy 1.18.1's defaults at lines 515 and 545, 690 and 718 of `scipy/signal/_spectral_py.py`.* Lines 515
  and 690 lie in the window's docstrings, which end "Defaults to a Hann window" at lines 520 and 693; lines 545 and 718
  are the scaling's docstrings. The overlap default, `noverlap = nperseg // 2`, stands at lines 526 to 527 (`welch`) and
  699 to 701 (`csd`), and `window='hann'` and `detrend='constant'` in the signatures at lines 497 to 498 and 672 to 673.
  The engine's comment cites these.
- *An empty mask was 0 in more places than 176.8 listed.* A preset wrote the FRA's mask 0 as `"all"`, its meaning for a
  tone's mask, and would have loaded it as a refusal; presets now write and read an empty list for it, in the FRA's
  section and in the generator's `fra_outputs`. The generator check's trace, recorded from the earlier Python gateway,
  sent `fra_outputs` with mask 0 at its step 28 to show it ignored; it now sends no mask, which both gateways ignore, so
  every recorded state stands (`update_gen_reference_mask.py`).
- *A free run's status has a total of 0, which the gateway took for an alignment's.* The gateway now keeps the newest
  external run it started or read a result of, and its status carries `kind: "external"`.
- *The FRA page had an element `fra-delay` already*, the group delay plot, so the Delay field is `fra-x-delay`.
- *A progress bar left without a value reads 0*, which the page's `put` would not write again; the page writes the value
  whenever the attribute is missing.

**The curve fit's correction.** For a measurement averaged over hits with $\tau_w > 0$, the Fit view's table adds
"Q, window out", each root's Q with $1/(2\pi\tau_w)$ added to its real part, the table's roots being in hertz; the
roots, $f_0$, Q and the curve stay the fit's, of the response as measured. Take a mode at $f_0 = 200$ Hz with
$\zeta = 0.01$, so $\sigma = 2\pi f_0\zeta = 12.566$ /s, and $\tau_w = 0.2$ s. The measured root's real part is
$-(\sigma + 1/\tau_w)/(2\pi) = -(12.566 + 5)/(2\pi) = -2.796$ Hz, so the fit's
$Q = f_0/(-2\,\mathrm{Re}\,r) = 200/5.592 = 35.8$. With $1/(2\pi\tau_w) = 0.796$ Hz added, $\mathrm{Re}\,r = -2.000$
Hz, and Q, window out, is $200/4.000 = 50.0$, the mode's $1/(2\zeta)$.

**The checks.** `engine/diagnostics/dsp_checks.cpp`, 1209 checks, none failed, 94 of them new:

- the equivalent count: 10 segments a hop apart give $100/10.5$, two such runs split by a break or a jump of the index
  $400/21$, and a frame at the overload level in segments 1 and 2 leaves runs of 1 and 7, $64/(25/3) = 7.68$, each to
  $10^{-12}$, with H1 and the coherence untouched by the frame left out and the coherence lowered without the threshold;
- a free run on an in-memory stream with $y[n] = 0.5\,x[n - 37]$ and the delay given as $37/48\,000$ s: H1 and H2
  within $7 \times 10^{-8}$ dB of $20\log_{10}0.5$ and $0$°, the coherence 1, 186 segments worth 176.26, as Eq. 578
  gives (error $6 \times 10^{-13}$); with a gap and an overloaded reference frame, one break, two segments left out
  and the count of three runs; with noise of the signal's power, the SNR row's mean over 211 bins 22.51 dB against
  $10\log_{10}176.26 = 22.46$ dB; a stalled input failed after 3 s; and the refusals in their words;
- a simulated hammer on one mode: H1 within 0.30 % of the mode with its decay rate raised by $1/\tau_w$, and that rate
  read from H1's half-power width as 17.65 /s against $12.566 + 5 = 17.57$ /s (Eq. 577), the mode's own being 12.57 /s;
  a second hit and an overload left out; a stop after two hits of ten kept them; a timeout after one hit kept it; and
  the refusals.

`fra_snr_checks` (26), `frontend/checks/layout_check.py` (318 comparisons), all 46 gateway checks (among them
`fra_check`, 312 with 30 new, `preset_check`, 183, and `gen_check`, 1852) and the page checks (`fra_page_check.js`
with 19 new, `generator_page_check.js`, `fra_fit_check.js`, `info_icons_check.js` among fourteen) pass. Nothing was run
on a sound card: the free run and the hits have been tried on streams written by the checks alone, and the page has not
been looked at in a browser.
