# The program against HP's dynamic signal analysers and the SR785: what is still missing

HP's dynamic signal analysers, from the 3561A of 1983 to the 35670A sold until 2018, set the pattern for what a
low-frequency analyser on the bench does: a spectrum, a two-channel response, a stepped sine, a curve fit, order
tracking, a capture to analyse later, and remote control; Stanford Research Systems' SR785, of the same class, is
compared in Section 7. This program covers most of that ground with a sound card,
and goes beyond the analysers in audio and acoustic measurements. This note lists, capability by capability, what the
analysers did and whether the program does it today, so that the gaps can be chosen from. The decisions are the
user's; Section 3 gives an order to take them in as a suggestion.

## 1. How the comparison was made

The analysers' capabilities come from their own documentation, listed at the end with the codes used here. The best
model of each generation counts: usually the 35670A with its options, and the 3562A or 3563A where the older
generation did more. The program's side was read from its code on main at ac67c3f9 (the pages, the gateway and the
engine), and updated after the eight additions of `framework_plan.md`, Section 51, not only from the plan's feature table, since much was built in the days before. The SR785's capabilities come from its datasheet and its product
page (SR1, SR2), and the program's side for them was read from main at 37f81450. Each capability is marked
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
| Spectrum | Zoom FFT: any centre frequency, down to 244 µHz resolution | 35670A (DS15 p. 3) | Partly | Single frequencies by the lock-in and the harmonic demodulator; the whole-band FFT up to its longest length; no band chosen by centre and span |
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
| Response | Stepped sine with automatic resolution, level and range | 35670A option 1D2 (C93 PDF 219); 3563A (D10 pp. 5-10 to 5-11) | Partly | The resolution refines itself where the response changes (framework_plan.md, Section 108.10); the level and the range stay as set |
| Response | Normalized variance of each point | 35670A (OG PDF 25) | Built | The SNR panel of every FRA method (Section 45) |
| Response | Curve fit with up to 40 poles and 40 zeros, coherence weighting; synthesis in s and z | 3562A (D9 p. 6); 3563A (D11 pp. 16-2 to 16-4, 16-36 to 16-37 and 16-48; chapter 17); 35670A option 1D3, with 20 poles and 20 zeros (TO p. 14) | Partly | The filter editor designs from poles and zeros; the FRA page fits a measured response in the 35670A's and the SR785's style, in the gateway, with 20 poles and 20 zeros and synthesis in s only (framework_plan.md, Section 111.15) |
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

1. **Stepped sine with automatic resolution and level.** The analysers' 130 to 140 dB of dynamic range in a stepped sine
   (OG p. 4-13; D14 p. 132) came from adapting the level and the range at each step, and from refining the steps where
   the response changes fast. The 3563A's auto resolution shows how (D10 p. 5-29, Figure 5-12): it compares each point
   with the one before, and where the response changed by more than 2 dB it measures again at a finer spacing, by a
   factor based on the transfer function's variance, up to 100 times the resolution set with RESLTN, which stays the
   coarsest spacing used; where the change is smaller, it sets the spacing to anticipate the change at the next point.
   The manual gives the reason: a narrow resonance is not skipped, and the whole sweep does not pay for a resolution
   that only parts of it need. The spacing thus follows the device's response, not a fixed law of frequency such as so
   many points per decade. The engine's stepped sine already measures each step's SNR (Section 45), which is the
   quantity such a rule needs: a step whose SNR falls below a threshold could be repeated at a higher level or a longer
   dwell, and a phase jump between two steps could insert one between them. The resolution is now built on both the
   FRA and the Sweeps pages (framework_plan.md, Section 108.10): the 3563A's test with a test for an extreme between
   two points, past a noise margin from each point's SNR; the level and the range at each step are not.
2. **Nyquist and Nichols displays of a response.** Control-loop work reads stability from them as much as from the
   margins the FRA page already gives. The data is there; only the plots are missing.
3. **A curve fit of a measured response.** The 3562A's best-known feature (D9 pp. 33–36), kept in the 3563A (D11
   pp. 16-2 to 16-4 and 16-36 to 16-37): poles and zeros fitted to a measured response, weighted by its coherence. The filter editor
   already has the pole-zero machinery for synthesis; framework_plan.md Section 111 plans the fit in the 35670A's
   and the SR785's style.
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

HP's analysers measured THD from harmonic markers (OG PDF 105) but offered no THD+N, dynamic-range or intermodulation
reading, no MLS or logarithmic-sweep impulse response, no distortion against frequency or level, and no room
parameters, Thiele-Small parameters or fractional-octave smoothing: none of these was found in DS15, TO and the
searched parts of OG and GP for the 35670A, nor in D7, D10 and D12 for the 3562A and 3563A; their S/N came only from
the coherence by trace math (OG PDF 354). The SR785 measures THD+N and sideband power from its markers and sound levels
with $L_\mathrm{eq}$ (SR1 pp. 4, 7), but its datasheet names no dynamic-range or intermodulation reading, no MLS or
logarithmic-sweep impulse response, no distortion against frequency or level, and no room or Thiele-Small parameters
(SR1 pp. 1–7). The program has all of these, a
lock-in with PLLs and feedback, calibrated sound pressure, recordings of hours streamed to disk rather than captures
in memory, and, on a good interface, a 24-bit converter at up to 192 kHz against the 35670A's 16 bits at 262 kSa/s
(SG10 PDF 320, PDF 27), and the SR785's 262 144 Sa/s on both inputs with 90 dB of dynamic range specified for its FFT
(SR1 pp. 6–7).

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

## 7. Stanford Research Systems' SR785

The SR785 is a two-channel dynamic signal analyser from dc to 102.4 kHz, the successor of the SR780, listed at
USD 15 950 (SR1 p. 1) and now discontinued (SR2). It covers the 35670A's ground measurement group by measurement group,
FFT, correlation, octave, swept sine, order tracking, time capture and time histogram (SR1 p. 1), and in places goes
further. Table 3 lists its capabilities as its datasheet gives them, marked against the program as in Table 1, and
Figure 2 counts the marks; Figure 1 and Section 3 stay with HP's analysers.

*Table 3. The SR785's capabilities and the program's state. Source: the SR785's datasheet (SR1) with its page, or its
product page (SR2). Plan sections are those of `framework_plan.md`.*

| Area | SR785 capability | Source | Here | Where it is here, or what is missing |
|---|---|---|---|---|
| Spectrum | FFT of 100, 200, 400 or 800 lines, real time to 102.4 kHz | SR1 pp. 5, 6 | Built | FFT of 256 to 524 288 points at the stream's rate, computed by the engine |
| Spectrum | Spans from 195.3 mHz to 102.4 kHz with any start frequency (zoom) | SR1 p. 6 | Partly | As Table 1: single frequencies by the lock-in and the harmonic demodulator, fine resolution only from long FFTs of the whole band |
| Spectrum | Each input its own single-channel analyser, with its own span, centre, resolution and averaging: a wide band and a zoom at once | SR1 pp. 1, 6 | Missing | One FFT length, window and average for every input |
| Spectrum | Vector, rms, unaveraged and peak-hold versions of every measurement acquired at once, shown without taking the data again | SR1 p. 1 | Missing | One averaging kind in force at a time |
| Spectrum | Averaging: rms, vector, peak hold, linear, exponential, percent overlap, overload reject, preview of each record | SR1 pp. 2, 5 | Partly | Linear, exponential and peak hold, overlap up to 87.5 %, the vector average of triggered frames (Section 52), clipped frames left out (Section 51.2); no preview and accept |
| Spectrum | Windows: uniform, Hanning, Blackman-Harris, flat top, Kaiser ($\beta = 12$), force and exponential, user-defined; for the correlations only, $[-T/2..T/2]$, $[0..T/2]$ and $[-T/4..T/4]$, which zero half of channel 1's record against wrap-around | SR1 p. 5; SR3 pp. 2-14, 2-38 to 2-39, 5-78 | Partly | Rectangular, Hann, Blackman–Harris of 4 and 7 terms and four flat tops (Section 63); the Kaiser window of $\beta = 12$ matches the 4-term Blackman–Harris (Section 8); no force, exponential or user-defined window; the correlation's windows are missing (Section 8) |
| Spectrum | Linear, power and cross spectrum, power spectral density, coherence, frequency response | SR1 p. 5 | Built | Main page in dBFS per bin or as a density (Section 60), its cross-spectrum, the FRA page |
| Spectrum | Time record, cross- and autocorrelation, orbit (channel 2's time record against channel 1's) | SR1 p. 5; SR3 pp. 2-38 to 2-39, 2-57 | Partly | Scope; cross-correlation against lag (Section 51.1); no autocorrelation; the orbit is the X–Y window (Section 8) |
| Spectrum | Histogram, probability density and cumulative distribution, with sample rate, samples and bins set | SR1 pp. 3, 5 | Built | Meters page (Section 42) |
| Spectrum | Real-time 1/1, 1/3 and 1/12 octave bands to ANSI S1.11-1986 Order 3 Type 1-D and IEC 225-1966, from 0.091 Hz to 40 kHz on one input (20 kHz on two), equal-confidence averaging | SR1 pp. 2, 7 | Partly | Bands of 1/1 to 1/24 octave with the centres and edges of IEC 61260-1, summed from the FFT's bins; not a conforming filter bank, no equal-confidence averaging |
| Spectrum | Sound level: Impulse, Peak, Fast, Slow and $L_\mathrm{eq}$ to ANSI S1.4-1983 and IEC 651-1979 Type 0; A, B and C weighting | SR1 pp. 2, 7 | Partly | Meters page: Fast, Slow, $L_\mathrm{eq}$ and the largest Fast level with A, C and Z weighting (IEC 61672-1), and a peak hold; no Impulse time weighting, no B weighting |
| Spectrum | Centile exceedance statistics of each octave band and of $L_\mathrm{eq}$ | SR1 pp. 2, 5 | Missing | The Meters trend keeps the levels over time (Section 55), but no percentile level is computed |
| Spectrum | Waterfall of FFT, octave and order measurements, stored every $n$ records (octave as fast as every 4 ms), with skew, threshold and slices | SR1 pp. 2, 4 | Partly | Spectrogram of the FFT with slices at the cursor (Section 51.4); no line waterfall, skew or octave waterfall |
| Spectrum | Order tracking: order maps, up to 400 tracked orders, order steps of 0.0075 to 1, run-up and run-down in polar and in magnitude and phase, rpm profile | SR1 pp. 2, 7 | Missing | As Table 1: a tachometer channel and resampling against it are needed |
| Spectrum | Markers: harmonic, band and sideband, THD, THD+N, sideband power, total power, peak find, linked dual-trace, absolute and relative | SR1 pp. 4, 5 | Partly | Harmonics with THD and THD+N in the measurements table, band power (Section 51.3), the list of peaks, cursors on every plot; no sideband-power marker |
| Spectrum | Marker statistics: maximum, minimum, mean and standard deviation over a section of the display | SR1 p. 4 | Missing | Statistics exist over time (lock-in, meters), not over a section of a trace |
| Spectrum | Frequency and damping marker for a single mode | SR1 pp. 4, 5 | Missing | The nearest is the fit of a loudspeaker's resonance on the Impedance page (Section 49) |
| Spectrum | Data tables of up to 100 points; limit tables of up to 100 segments with go/no-go | SR1 p. 4 | Partly | Limit lines with pass and fail on the FRA magnitude (Section 51.7); no data tables, no limits on the spectrum |
| Spectrum | User math on rms, vector and unaveraged data, stored files and constants: FFT and its inverse, $j\omega$, $d/dx$, log, exp, group delay, A, B and C weighting, at full rate | SR1 pp. 3–5 | Partly | As Table 1: a stored response, its difference and its ratio on the FRA page (Section 51.7), group delay; no general arithmetic |
| Spectrum | Transducer units: V/EU, EU/V or dB; m, in, m/s², g, kg, lb, N, dyn, Pa, bar; dB SPL, V, V², dBV, dBm, V²/Hz, V/√Hz | SR1 pp. 3, 5 | Partly | Volts, dBV, dBu and dB SPL through the calibration (Section 29), densities per √Hz (Section 60); no other engineering units, no dBm |
| Spectrum | Views: magnitude (linear, log, dB, squared), real and imaginary part, phase, unwrapped phase, Nichols, Nyquist, polar | SR1 p. 5 | Partly | Magnitude in dB, wrapped and unwrapped phase, Nyquist and Nichols loop plots on the FRA page (Section 51.6); real and imaginary parts only as the Impedance page's $R_s$ and $X_s$; no polar view |
| Spectrum | Displays: single, dual, both inputs overlaid, saved traces under live data, zoom and pan | SR1 pp. 4, 5 | Partly | Every input on one plot and several plots on a page; a stored trace under live data on the FRA page only |
| Generator | Sine and two-tone sine with harmonics below −80 dBc, white and pink noise, chirp, burst noise, burst chirp, swept sine | SR1 pp. 3, 5, 7 | Built | Four tones, noises, bursts, chirps and the MLS on the Generator and FRA pages; the distortion is the interface's |
| Generator | Arbitrary waveform of up to 2 Msamples from its memory or the capture buffer, at a variable output rate | SR1 pp. 3, 7 | Built | Tables from files and recordings, and files played from disk (Section 48) |
| Generator | Output from 0.1 mVp to 5 Vp in 0.1 mVp steps, dc offset to ±5 V, below 5 Ω, ±100 mA | SR1 p. 7 | Hardware | The interface's output; sound cards block dc |
| Response | Swept sine with 145 dB of dynamic range, the input range, the source level and the frequency resolution chosen automatically | SR1 pp. 3, 7 | Partly | As Table 1: the frequency resolution refines itself (framework_plan.md, Section 108.10); the level and the range stay as set |
| Response | Up to 2000 points, linear or logarithmic over up to eight decades | SR1 p. 3 | Partly | Any number of logarithmically spaced points (Section 57); no linear spacing; the decades are bounded by the interface's band |
| Response | Curve fit with 20 poles and 20 zeros (non-iterative rational fraction) of FFT and swept-sine data, the order chosen automatically or by hand; pole-zero, pole-residue and polynomial forms; synthesis with gain, delay and frequency scale | SR1 pp. 4, 7 | Built | The FRA page's curve fit: Max Order or Fixed Order with 20 poles and 20 zeros, the three forms with the frequency scale, synthesis with gain and delay (framework_plan.md, Section 111.15) |
| Response | Impact testing: preview and accept or reject each record, force and exponential windows | SR1 pp. 2, 5 | Missing | As Table 1: no hammer workflow |
| Data | Time capture of both inputs at 262 144 Sa/s, 2 Msamples (8 Msamples optional), played back into every measurement group but swept sine, with the results panned along the capture | SR1 pp. 3, 5, 7 | Partly | As Table 1: recordings stream to disk for hours; reading them back into the analyses is not built |
| Data | Triggering: continuous, internal, external analogue or TTL, source, automatic or manual arming, GPIB, rpm step, time step; up to 8000 samples before and 100 000 after the trigger | SR1 pp. 5, 6 | Partly | Scope: an edge on any input (which can carry an external trigger) or the generator's tone, auto, normal, free running and single, holdoff and the share before the trigger; no TTL input, rpm or time steps, or delay after the trigger |
| Data | Remote control of every function over IEEE-488.2 and RS-232 | SR1 p. 7 | Partly | As Table 1: the engine's command ring and the Python library; a program interface is planned (Section 50) |
| Data | Printing and plotting (PCL, PostScript, HP-GL), GIF, PCX and EPS files, an annotation editor, a USB drive | SR1 pp. 4, 7 | Partly | CSV, WAV and HDF5 files and snapshots on the Files page; no printable report and no annotation |
| Data | Conversion to ASCII, Universal File Format, HP SDF and MATLAB MAT; SDF and SR780 files read; a viewing program for Windows | SR1 pp. 4, 5 | Partly | CSV and HDF5, which MATLAB reads; no UFF, SDF or MAT file, and no import of other instruments' files |
| Hardware | Dc to 102.4 kHz, ac coupling at 0.16 Hz | SR1 pp. 1, 6 | Hardware | Sound cards block dc below a few hertz |
| Hardware | Inputs from −50 to +34 dBV full scale in 2 dB steps, 57 Vp at most, single-ended or differential, floating or grounded, 1 MΩ with 50 pF, 90 dB common-mode rejection at 1 kHz | SR1 p. 6 | Hardware | The interface's own inputs and gain, set from the Input settings |
| Hardware | ICP supply of 4.8 mA at 26 V; an analogue A-weighting filter ahead of the converter | SR1 p. 6 | Hardware | Phantom power only, on interfaces that have it; the A weighting is computed |
| Hardware | Tachometer input, 1 to 2048 pulses per revolution, rpm to ±50 ppm | SR1 p. 6 | Hardware | As Table 1: an audio channel could carry the pulses |
| Hardware | Specified performance: 90 dB dynamic range typical (80 dB guaranteed) in FFT and octave, harmonic and intermodulation distortion below −80 dB, a full-span noise floor of −100 dBfs, input noise below 10 nV/√Hz above 200 Hz, crosstalk below −145 dB | SR1 p. 6 | Hardware | Set by the interface; this program measures it per set-up (for example `framework_plan.md`, Sections 53 and 63) |
| Hardware | Specified accuracy: ±0.2 dB on one input, ±0.05 dB and ±0.5° between the inputs to 51.2 kHz, frequency to 25 ppm from 20 to 40 °C | SR1 p. 6 | Partly | As Table 1: measured per set-up by the calibration (Section 29), with no maker's specification |

Figure 2 counts the marks by area.

![Figure 2](figures/sr785_gaps.png)

*Figure 2. The SR785's capabilities of Table 3, by area: built here, partly built, missing, and decided by the hardware.
Drawing: `scripts_archive/fig_sr785_gaps.py`, which reads the marks from Table 3.*

**Where the SR785 goes beyond HP's analysers.** Against Table 1 it adds two inputs analysed with spans of their own, every
averaging kind acquired at once, up to 400 tracked orders against the 35670A's tracks of 5, 1/12-octave bands with
centile exceedance statistics and sound levels with $L_\mathrm{eq}$, THD+N and sideband power among its markers,
statistics over a section of a trace, a frequency and damping marker, a force and exponential window for impact
tests, correlation windows that keep the correlation from wrapping around, an orbit display,
a swept sine of 145 dB with automatic level, range and resolution, and files in the formats of modal-analysis programs
and MATLAB. It does less in places: a curve fit of 20 poles and 20 zeros against the 3562A's 40 and 40, and limit tables
of 100 segments against the 35670A's 800.

**What it adds to the gaps.** Table 3 marks as missing, beyond the items of Table 1: two inputs with spans of their own,
every averaging kind kept at once, exceedance statistics, a statistic over a section of a trace, a frequency and damping
marker, the force, exponential and user-defined windows, and the correlation's windows (marked "Partly" in the windows' row).
Some of them build on what the program computes already, as the items of Table 2 did: an autocorrelation from a
channel's averaged power spectrum, by the inverse transform that the cross row already applies to two channels; an
orbit display of two scope traces against each other, since built (Section 8); statistics over a section of a plotted trace; and a linear spacing
of the stepped sine's points. Section 8 works out three of them. The others are larger: independent spans per
input, every averaging kind kept at once, percentile levels from the Meters trend, and files in UFF or MAT form. Their
order is the user's choice.

## 8. What a Kaiser window, the correlation's windows and an orbit display would take

Three of the SR785's additions looked small enough to build next. Its manual (SR3) says what each is, and the program's
code on main at dd6ad4c2 shows what each would take. In order of the work: the orbit needs the main page alone, the
Kaiser window a dozen small edits that pay only with $\beta$ as a setting, and the correlation's windows a change in
the engine's cross row.

**A Kaiser window at the SR785's setting adds nothing.** The SR785's Kaiser window is

$$
w_i = \frac{I_0\!\left(\beta\sqrt{1 - \left(\frac{i - N/2}{N/2}\right)^2}\right)}{I_0(\beta)} , \qquad
\beta = \pi\alpha = 0.1\,R = 12 , \tag{1}
$$

for $i = 0, \ldots, N - 1$, with $I_0$ the modified Bessel function of the first kind of order zero, $N$ the record's
length and $R = 120$, a fixed constant of the analyser (SR3 p. 2-14). Table 4 gives its figures beside the program's
windows, computed from their definitions, and Figure 3 their responses. Its noise bandwidth, first zero, highest
sidelobe and scalloping loss are those of the 4-term Blackman–Harris the program already has, within 0.3 %, 0.05 bins,
2.1 dB and 0.01 dB; the scalloping loss of 0.82 dB is the manual's "about 0.8 dB". A Kaiser window earns its place only
with $\beta$ as a setting, which trades the sidelobes against the main lobe's width continuously: $\beta = 9$ gives
$-66$ dB sidelobes in a main lobe of 3.03 bins. Which values to offer is the user's choice. As one more fixed window it
is a small change in about a dozen files that list the windows: the engine's window table (`engine/src/spectrum.cpp`,
with a series for $I_0$, since every window there is a cosine sum), the gateway's copy for its reference path and its
table of main-lobe widths for the measurements (`gateway/src/processing.cpp`, `measure.cpp`), the page's table of noise
bandwidths (`frontend/web/fftdialog.js`), the windows' lists on the pages, in the files and in the Python reference
(`frontend/scm_client`), and the checks that recompute each window's noise bandwidth. With $\beta$ as a setting, it
must also travel with the spectrum's settings to the engine, and the noise bandwidth and the main-lobe width must be
computed rather than looked up.

*Table 4. The SR785's Kaiser window beside the program's windows, at $N = 4096$: the noise bandwidth
$N\sum w_i^2/(\sum w_i)^2$, the first zero, the highest sidelobe and the highest sidelobe more than 8 bins from a tone,
of the transform zero-padded 64 times, and the scalloping loss half a bin from a tone
(`scripts_archive/fig_window_kaiser.py`).*

| Window | Noise bandwidth (bins) | First zero (bins) | Highest sidelobe (dB) | Highest beyond 8 bins (dB) | Scalloping loss (dB) |
|---|---|---|---|---|---|
| Kaiser, $\beta = 12$ (the SR785's) | 2.009 | 3.95 | $-89.9$ | $-104.1$ | $-0.82$ |
| Kaiser, $\beta = 9$ | 1.758 | 3.03 | $-66.3$ | $-80.5$ | $-1.07$ |
| Blackman–Harris, 4 terms | 2.004 | 4.00 | $-92.0$ | $-94.7$ | $-0.83$ |
| Blackman–Harris, 7 terms | 2.632 | 7.00 | $-180.1$ | $-180.4$ | $-0.48$ |
| HFT144D | 4.539 | 7.00 | $-144.0$ | $-144.0$ | $-0.00$ |

![Figure 3](figures/sr785_kaiser_window.png)

*Figure 3. The responses of the windows of Table 4 against the distance from a tone in bins. The SR785's Kaiser window
lies on the 4-term Blackman–Harris through the main lobe. Drawing: `scripts_archive/fig_window_kaiser.py`.*

**Why the Kaiser window is worse than the program's windows.** On each figure of Table 4 one of the program's windows
is as good or better; the numbers are those printed by `scripts_archive/fig_window_kaiser.py`.

- **Against the 4-term Blackman–Harris,** which has the same main lobe (2.004 against 2.009 bins of noise bandwidth,
  first zero at 4.00 against 3.95 bins) and the same scalloping loss (0.83 against 0.82 dB), the Kaiser window's
  highest sidelobe is 2.1 dB higher: $-89.9$ against $-92.0$ dB, 4 bins from the tone. Its sidelobes are lower only from
  6 to 14 bins, by up to 9.7 dB ($-102.8$ against $-93.1$ dB at 7 bins); nearer the tone, and from about 16 bins on,
  the Blackman–Harris's are as low or lower, and the two meet near $-122$ dB at 59 bins. That stretch is what the
  manual means by the Kaiser window's "lowest side-lobes" and "best for selectivity" (SR3 p. 2-14). The SR785's own
  Blackman-Harris, $1.0 - 1.36109\cos(2\pi i/N) + 0.39381\cos(4\pi i/N) - 0.032557\cos(6\pi i/N)$ (SR3 pp. 2-13 to
  2-14), is the program's 4-term Blackman–Harris divided by 0.35875.
- **Against the 7-term Blackman–Harris,** chosen where a strong tone must not hide a weak one near it, its sidelobes
  are 90 dB higher ($-89.9$ against $-180.1$ dB) for a noise bandwidth smaller by only 0.62 bins (2.009 against
  2.632).
- **Against HFT144D,** chosen where a tone's level must be read wherever it falls between two bins, its scalloping
  loss is 0.82 dB, where HFT144D's is below 0.01 dB.

So the Kaiser window would be worth having only as a trade between these that the user tunes, with $\beta$ as a
setting.

**The time-limited windows belong to the correlation.** The SR785 offers $[-T/2..T/2]$, $[0..T/2]$ and $[-T/4..T/4]$
only for its correlation measurements (SR3 p. 5-78). An FFT treats a record as periodic, so a correlation computed
through it wraps around beyond half the record. The SR785 therefore applies one of these windows to channel 1's record
and none to channel 2's, $\mathrm{invFFT}(\mathrm{FFTu}_2 \cdot \mathrm{FFT}_1^{*})$: $[0..T/2]$ zeroes the record's
second half, $[-T/4..T/4]$ its first and last quarters, and $[-T/2..T/2]$ is uniform, for signals that last less than
half the record (SR3 pp. 2-38 to 2-39). The program's correlation transforms back the averaged cross-spectrum of two
segments windowed alike, a circular correlation shown from $-N/4$ to $N/4$ frames, whose window lowers the peak at
large lags and pulls a broad peak towards lag zero (`framework_plan.md`, Section 51.1). The SR785's form removes both.
In the program it would be a choice in the engine's cross row (`engine/src/spectrum.cpp`): channel $a$'s segment with
half of it set to zero and channel $b$'s without a window. Its check would be a delayed noise whose correlation peak
keeps its height out to the largest lag. That is a change to the engine's averaging, with a setting and a check, not
one more window in the lists.

**The orbit is a change to the main page.** The SR785's orbit is channel 2's time record plotted against channel 1's
(SR3 p. 2-57), the X–Y display of an oscilloscope. The program's scope sends every frame of a trace when the trace has
no more than twice as many frames as the plot has pixels, and pairs of minima and maxima otherwise
(`engine/src/live.cpp`). The page sets the pixel count, and the gateway takes up to 65 536
(`gateway/src/main_page.cpp`). An orbit plot can therefore ask for as many points as the trace has frames, and draw one
input against another, for traces of up to 131 072 frames per channel: 2.7 s at 48 kHz, 0.68 s at 192 kHz. Longer
traces come as minima and maxima, which an orbit cannot use; for them the engine would send every $k$-th frame
instead, a small change in the same function. Each trace is then at most 512 KiB per channel (131 072 values of
32 bits), sent with every new trace.

**The orbit is built.** It is the program's X–Y window (`framework_plan.md`, Section 76): a browser window of its
own, opened from the main page's scope, which draws one input against another on equal (1:1) or independent scales.
While it is open the main page asks for every frame of the span, so that traces of up to 131 072 frames per channel
come whole, as worked out above; longer ones still come as minima and maxima, and the window then asks for a shorter
span. The engine's every-$k$-th-frame reduction is not built.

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
- SR1: Stanford Research Systems, SR785 Dynamic Signal Analyzer, datasheet (7 pages, undated),
  https://www.thinksrs.com/downloads/pdfs/catalog/SR785c.pdf
- SR2: Stanford Research Systems, SR785 product page (marked discontinued), https://www.thinksrs.com/products/sr785.html,
  read 14 December 2026
- SR3: Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, Revision 1.6
  (September 2023), https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf
