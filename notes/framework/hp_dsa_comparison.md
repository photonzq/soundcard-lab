# The program against HP's dynamic signal analysers: what is still missing

HP's dynamic signal analysers, from the 3561A of 1983 to the 35670A sold until 2018, set the pattern for what a
low-frequency analyser on the bench does: a spectrum, a two-channel response, a stepped sine, a curve fit, order
tracking, a capture to analyse later, and remote control. This program covers most of that ground with a sound card,
and goes beyond the analysers in audio and acoustic measurements. This note lists, capability by capability, what the
analysers did and whether the program does it today, so that the gaps can be chosen from. The decisions are the
user's; Section 3 gives an order to take them in as a suggestion.

## 1. How the comparison was made

The analysers' capabilities come from their own documentation, listed at the end with the codes used here. The best
model of each generation counts: usually the 35670A with its options, and the 3562A or 3563A where the older
generation did more. The program's side was read from its code on main at ac67c3f9 (the pages, the gateway and the
engine), and updated after the eight additions of `framework_plan.md`, Section 51, not only from the plan's feature table, since much was built in the days before. Each capability is marked
in the column "Here" with one word:

- **Built**: the program does it, at least as fully as the analyser.
- **Partly**: the program does part of it, or the same thing another way; the last column says what is missing.
- **Missing**: the program does not do it.
- **Hardware**: it depends on the analyser's input or output circuits, which a sound card has or lacks; software can
  only work around it.

## 2. The capabilities, one by one

*Table 1. The analysers' capabilities and the program's state. HP model and source: the best model, with the page of
its documentation (codes at the end). Plan sections are those of `framework_plan.md`.*

| Area | Capability | HP model and source | Here | Where it is here, or what is missing |
|---|---|---|---|---|
| Spectrum | Averaged spectrum: rms (linear), exponential, peak hold | 35670A (DS15 pp. 2–3) | Built | Main page, Averaging: linear over frames or a duration, exponential, peak hold |
| Spectrum | Time (vector) averaging of triggered records, overload reject, preview and accept | 35670A (DS15 pp. 2–3) | Partly | The scope's triggered average of time records and the spectrum's vector average of triggered frames (Section 52), clipped FFT frames left out and counted (Section 51.2); no preview and accept of single records |
| Spectrum | Zoom FFT: any centre frequency, down to 122 µHz resolution | 35670A (DS15 p. 3) | Partly | Single frequencies by the lock-in and the harmonic demodulator; the whole-band FFT up to its longest length; no band chosen by centre and span |
| Spectrum | Log-resolution FFT, 80 proportional filters per decade | 3562A (D13 p. 630) | Partly | Fractional-octave bands and a logarithmic axis from the FFT |
| Spectrum | Real-time octave bands to ANSI S1.11 Order 3 Type 1-D, equal-confidence averaging | 35670A option 1D1 (DS15 p. 8) | Partly | Bands summed from the FFT's bins, not a standards-conforming filter bank |
| Spectrum | Waterfall with skew, markers and slices, up to 32 767 traces | 35670A (DS15 p. 2; OG PDF 181) | Partly | Colour spectrogram, waterfall or classic orientation, with a cursor and spectrum/time slices at the cursor (Section 51.4); no line waterfall or skew |
| Spectrum | Histogram, probability density and cumulative distribution of the samples | 35670A (DS15 p. 2) | Built | Meters page (Section 42) |
| Spectrum | Auto- and cross-correlation | 35670A (DS15 p. 2); 3562A (D7 p. 16) | Partly | Cross-correlation against lag (plain and phase-transformed) with delay readout on the main page (Section 51.1) and output-to-input delay on the Lock-in page; no autocorrelation display |
| Spectrum | Order tracking with a tachometer: order maps, tracks of 5 orders, RPM profiles | 35670A option 1D0 (TO pp. 9–10; DS15 p. 8) | Missing | Needs a tachometer channel and resampling against it |
| Spectrum | AM, FM and PM demodulation of a zoomed band, feeding averaging, response and histograms | 3562A (D9 pp. 23–24) | Partly | Amplitude and phase against time from the lock-in, frequency from its PLL; no demodulated spectrum |
| Spectrum | Trace math: arithmetic, FFT and its inverse, ln, exp, ×jω, ÷jω, user functions; cepstrum, Hilbert envelope | 35670A (DS15 p. 3; OG pp. 18-9 to 18-12) | Partly | Stored response overlay, difference in dB and ratio on the FRA page (Section 51.7); general arithmetic, FFT/inverse, ×jω/÷jω, cepstrum and Hilbert envelope still missing |
| Spectrum | Engineering units with a transducer's sensitivity, integration and differentiation (×jω, ÷jω) | 35670A (TO pp. 3, 6); 3563A (D10 p. 7-45) | Partly | Volts and pascals through the calibration (Section 29); no other units (g, m/s²) and no integration |
| Spectrum | Harmonic marker with THD | 35670A (OG PDF 105) | Built | The measurements table: harmonics, THD, THD+N |
| Spectrum | Band-power and sideband-power markers | 35670A (TO p. 6; OG PDF 106) | Partly | Band-power box on the main page showing level and rms in a chosen band shaded on the spectrum (Section 51.3), plus intermodulation readings; no sideband-power marker |
| Spectrum | Time-parameter markers: rise time, overshoot, settling | 35670A (OG PDF 124) | Partly | 10–90 % rise and fall time, overshoot, 50 % pulse width, duty cycle and IEEE 181 state levels on the scope (Section 51.5); settling time still missing |
| Spectrum | Limit tests with up to 800 segments, data tables | 35670A (TO pp. 6–7) | Partly | Upper and lower CSV limit lines with failing points circled and pass/fail verdict on the FRA magnitude (Section 51.7); no spectrum limit lines or data tables |
| Generator | Sine, random, burst random, periodic and burst chirp, pink noise | 35670A (GP pp. 19-3 to 19-5) | Built | Tones, noise, bursts, chirp tables, periodic noises and the MLS (Generator and FRA pages) |
| Generator | Arbitrary waveform | 35670A option 1D4 (SG10 p. 1-15; TO p. 15) | Built | Tables from files and recordings (Section 48) |
| Generator | Step, pulse and ramp | 3563A (D12 p. 2-4) | Partly | Square, triangle, sawtooth and dc; no single step or pulse of a set width |
| Generator | Source translated into the zoom band | 35670A (TO p. 7) | Missing | Follows a zoom FFT |
| Response | Two-channel response with coherence | 35670A (OG PDF 24) | Built | FRA page, H1, H2 and coherence |
| Response | Stepped sine with settle and integrate time | 35670A option 1D2 (OG p. 4-13) | Built | FRA page |
| Response | Stepped sine with automatic resolution, level and range | 35670A option 1D2 (C93 PDF 219); 3563A (D10 pp. 5-10 to 5-11) | Missing | The steps are fixed before the run, at one level |
| Response | Normalized variance of each point | 35670A (OG PDF 25) | Built | The SNR panel of every FRA method (Section 45) |
| Response | Curve fit with up to 40 poles and 40 zeros, coherence weighting; synthesis in s and z | 3562A (D11 pp. 16-2 to 16-3, chapter 17); 35670A option 1D3 (TO p. 14) | Missing | The filter editor designs from poles and zeros; a fit of a measured response is planned (Section 34) |
| Response | Nyquist, Nichols and polar displays | 35670A (DS15 p. 2); 3563A (D10 p. 2-13) | Built | Nyquist and Nichols loop plots with critical point, nearest approach and sensitivity peak on the FRA page (Section 51.6), plus Nyquist on the Impedance page |
| Response | Gain and phase margin | 3563A (D10 pp. 8-25 to 8-30) | Built | FRA page, loop margins |
| Response | Group delay with an aperture | 35670A (OG PDF 112) | Built | FRA page |
| Response | Impulse response | 35670A, by inverse FFT of a response (DS15 p. 3) | Built | Log sweeps, MLS and periodic noise with gating (FRA page) |
| Response | Impact testing: force and exponential windows, preview, accept or reject | 35670A (TO p. 7) | Missing | No hammer workflow |
| Data | Time capture and its analysis afterwards: FFT, octave, order, histogram, correlation | 35670A (DS15 p. 3; TO p. 15) | Partly | Recordings stream to disk for hours (Record panel); reading them back into the analyses is not built |
| Data | Remote control (SCPI over GPIB), Instrument BASIC, keystroke recording, test sequences | 35670A (DS15 p. 7; TO p. 13); 3563A (D10 pp. 10-1 to 10-2) | Partly | The engine's command ring and the Python library; a program interface is planned (Section 50) |
| Data | Plots, prints and reports | 35670A (TO p. 9) | Partly | CSV and WAV files and snapshots; no printable report |
| Data | Real-time and lost-data indicators | 35670A (GP p. C-3) | Built | Gap records, the header's breaks in the input |
| Data | Overload indicators | 35670A (GP PDF 37) | Built | Clipping counts and badges |
| Hardware | DC coupling, 64 µHz to 102.4 kHz | 35670A (SG10 p. 1-8); 3562A (D5 p. 1-7) | Hardware | Sound cards block dc below a few hertz |
| Hardware | Input ranges +27 to −51 dBV in 2 dB steps, 42 V peak, 1 MΩ, floating inputs, autorange | 35670A (SG10 p. 1-8) | Hardware | The interface's own gain; the Input settings set it, without autorange |
| Hardware | ICP supply for accelerometers and measurement microphones | 35670A (SG10 p. 1-8) | Hardware | Phantom power only, on interfaces that have it |
| Hardware | Tachometer input | 35670A (DS15 p. 7) | Hardware | An audio channel could carry the pulses |
| Hardware | External reference clock or external sampling | 3562A (D7 p. 17); 3563A (D10 p. 3-64) | Hardware | Word clock on some interfaces; clock-drift correction is still to build |
| Hardware | Specified accuracy ±0.15 dB, channel match ±0.04 dB and ±0.5° | 35670A (DS15 p. 4; SG10 p. 1-7) | Partly | Measured per set-up by the calibration (Section 29); no maker's specification |

Figure 1 counts the marks by area.

![Figure 1](figures/hp_dsa_gaps.png)

*Figure 1. The analysers' capabilities of Table 1, by area: built here, partly built, missing, and decided by the
hardware. Drawing: `scripts_archive/fig_hp_dsa_gaps.py`, which reads the marks from Table 1.*

## 3. What is missing, in a suggested order

The order weighs how often a bench user of these analysers needed a capability against how much of it the program
already holds. It is a suggestion for the user to change.

1. **Stepped sine with automatic resolution and level.** The analysers' 130 to 140 dB of dynamic range in a stepped
   sine (OG p. 4-13; D14 p. 132) came from adapting the level and the range at each step, and from refining the
   steps where the response changes fast. The engine's stepped sine already measures each step's SNR (Section 45),
   which is the quantity such a rule needs: a step whose SNR falls below a threshold could be repeated at a higher
   level or a longer dwell, and a phase jump between two steps could insert one between them.
2. **Nyquist and Nichols displays of a response.** Control-loop work reads stability from them as much as from the
   margins the FRA page already gives. The data is there; only the plots are missing.
3. **A curve fit of a measured response.** The 3562A's best-known feature: poles and zeros fitted to a measured
   response, weighted by its coherence (D11 pp. 16-2 to 16-3). The filter editor already has the pole-zero
   machinery for synthesis; Section 34 plans the fit.
4. **Correlation display.** The gateway already cross-correlates a noise burst's output frames with the input frames
   to measure the output-to-input offset (`gateway/src/delta_est.h`), and the engine aligns its runs the same way
   (`engine/src/xcorr.cpp`); a page that shows auto- and cross-correlation against lag would cover the analysers'
   correlation mode.
5. **Math on traces with engineering units and integration.** Ratios of two stored traces, ×jω and ÷jω for
   accelerometers, units other than volts and pascals. This is also the base for the cepstrum and the Hilbert
   envelope.
6. **Limit lines and test sequences.** The analysers ran production tests with limit lines, beeps and programs
   (TO pp. 6–7, 13). The program interface of Section 50 would carry the sequences; limit lines belong on the pages.
7. **Analysis of recordings.** The recorder already writes hours of samples with their block records; feeding a
   recording to the spectrum, the octave bands, the histogram and the correlation, as the 35670A did with its time
   captures (DS15 p. 3), would close the loop.
8. **A zoom FFT with a source translated into the band.** Fine resolution around a frequency, for close sidebands and
   mechanical resonances; the lock-in covers single frequencies already.
9. **Time averaging of triggered records.** Synchronous averaging below the noise, with overload rejection; it needs
   the scope's trigger and an average of records rather than of powers.
10. **Order tracking.** A large piece of work for rotating machinery, with a tachometer on an audio channel; it fits
    the program less well than the items above.
11. **Real-time octave bands to ANSI S1.11 and impact testing.** Standards-conforming filter banks and a hammer
    workflow; both are specialised.

## 4. What the hardware decides

A sound card cannot measure down to dc, takes its input through its own gain stages rather than calibrated ranges with
autorange, has no ICP supply and no tachometer input, and usually runs on its own clock. Section 29's calibration gives
volts and pascals with an accuracy measured for each set-up, but no maker's specification stands behind it. A
dc-coupled interface, or a small front end with ICP supply and switched ranges, would close most of these; the program
would then need the ranges in its calibration and an autorange rule.

## 5. Where the program goes beyond the analysers

The analysers measured THD from harmonic markers (OG PDF 105) but offered no THD+N, dynamic-range or intermodulation
reading, no MLS or logarithmic-sweep impulse response, no distortion against frequency or level, and no room
parameters, Thiele-Small parameters or fractional-octave smoothing: none of these was found in DS15, TO and the
searched parts of OG and GP for the 35670A, nor in D7, D10 and D12 for the 3562A and 3563A; their S/N came only from
the coherence by trace math (OG PDF 354). The program has all of these, a
lock-in with PLLs and feedback, calibrated sound pressure, recordings of hours streamed to disk rather than captures
in memory, and, on a good interface, a 24-bit converter at up to 192 kHz against the 35670A's 16 bits at 262 kSa/s
(SG10 PDF 320, PDF 27).

## 6. Low-hanging items

Several of the gaps need little new code, because what they compute is already there: the FRA's complex response, the
spectrum's bins with its window's noise bandwidth, the engine's averaged cross-spectrum, the scope's trace. Table 2
lists them, smallest first, with what each reuses. "Page" means a change to one page's script; "engine" or "gateway"
means a new form of an existing computation there, with the page to show it. All eight items in Table 2 are now built;
see `framework_plan.md`, Section 51, and `interfaces.md`, Section 30.

*Table 2. Gaps that build on what the program already computes.*

| Item | Where | What it reuses | What it adds |
|---|---|---|---|
| Nyquist and Nichols plots of a response | FRA page | The gain and phase rows of every result | A plot kind beside Bode: imaginary against real part, and gain in dB against phase, with the critical point and margin lines |
| Band-power marker | Main page | The spectrum's bins and the window's equivalent noise bandwidth (`FftDialog.enbwBins`) | The rms in a band chosen on the plot: the bins' powers summed and divided by the bandwidth in bins, in the units in force |
| A stored trace, its difference and its ratio | FRA page, then the spectrum | The result the page holds | Store a result, show it under the next, and plot the difference in dB or the ratio; the core of trace math |
| Slices of the spectrogram | Main page | The spectrogram's rows | At the cursor, that row's spectrum and that frequency's level against time |
| Limit lines with pass and fail | FRA page | The magnitude row | An upper and a lower mask from a CSV file, the points outside marked, pass or fail per run |
| Delay and correlation between two inputs | Engine and main page | The averaged complex cross-spectrum $G_{ab}$ of the cross-spectrum (`welch_cross`), which the row now gives only as its magnitude or real part | A third form of the cross row: the inverse transform of $G_{ab}$, optionally divided by $\lvert G_{ab} \rvert$ first (phase transform, which sharpens the peak for coloured signals), as correlation against lag; the page reads the peak's lag to a fraction of a frame (a parabola through the peak) as the delay in ms and its height as the correlation |
| Rise time, overshoot, pulse width, duty cycle | Gateway (`measure.cpp`) and main page | The scope's trace and its measurements (mean, rms, peak to peak, crest factor) | 10 to 90 % rise and fall, overshoot in %, width at half height, duty cycle, in the measurements table |
| Overload rejection in the spectrum average | Engine (`spectrum.cpp`) | The Welch segments | Segments holding a sample at or above 0.999 FS left out of the average and counted |

Not among them: the adaptive stepped sine needs new logic in the engine's run (each step repeated or split on its SNR
and phase), the curve fit a fitting method, and order tracking, the analysis of recordings and a standards-conforming
octave filter bank are larger pieces still.

## Sources

- DS15: Keysight 35670A Data Sheet, 5966-3064E, 21 May 2015,
  http://web.archive.org/web/20150824114127id_/http://literature.cdn.keysight.com:80/litweb/pdf/5966-3064E.pdf
- TO: Keysight 35670A Technical Overview, 5966-3063E, 2 Dec 2017,
  https://assets.testequity.com/te1/Documents/pdf/keysight/Keysight_5966-3063_Technical_Overview_1025.pdf
- OG: Agilent 35670A Operator's Guide, 35670-90053, Oct 2000,
  https://xdevs.com/doc/HP_Agilent_Keysight/HP%2035670A%20Operator.pdf
- GP: GPIB Programming with the Agilent 35670A, 35670-90057, Dec 2000,
  https://xdevs.com/doc/HP_Agilent_Keysight/HP%2035670A%20GPIB%20Programming.pdf
- SG10: Agilent 35670A Service Guide, 35670-90066, March 2010, https://xdevs.com/doc/HP/35670A.pdf
- C93: HP Catalog 1993, https://hparchive.com/Catalogs/HP-Catalog-1993.pdf
- D5: Service Manual Model 3562A, 03562-90010, Sept 1985, https://archive.org/download/hp_3562A/3562A.pdf
- D7: HP 3562A brochure with specifications, 5954-7958, https://hparchive.com/Brochures/HP-3562A-Brochure.pdf
- D9: Hewlett-Packard Journal, Jan 1987,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1987-01.pdf
- D10, D11: HP 3563A Operating Manual, Volumes I and II, 03563-90000, Feb 1990,
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V1%20Feb90.pdf and
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V2%20Feb90.pdf
- D12: HP 3563A Installation Guide, 03563-90007, Oct 1989, https://archive.org/download/manualzilla-id-7029552/7029552.pdf
- D13: HP Catalog 1985, https://hparchive.com/Catalogs/HP-Catalog-1985.pdf
- D14: HP Catalog 1990, https://hparchive.com/Catalogs/HP-Catalog-1990.pdf
