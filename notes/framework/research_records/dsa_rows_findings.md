# Sixteen programs on the eight rows that HP's analysers added to the feature matrix (read 2026-12-08)

Research record behind the eight rows of the feature matrix (framework plan, Section 20, Figure 17 and Table 29) that
came from HP's dynamic signal analysers (research_records/hp_dsa_findings.md): curve fit and pole-zero synthesis,
order tracking with a tachometer, a histogram of the samples, AM/FM/PM demodulation, math on traces, stepped sine with
automatic resolution or level, gain and phase margin, and limit lines with pass/fail. It starts from the research
records on the programs in ../../research_records/ and adds the documents listed at the end. PDFs were read from
rendered pages; text extraction only located pages.

Marks: Y the program's own documentation says it can; P partly, indirectly, only through a script the user writes,
or only in a higher-priced edition, option or add-on (the matrix's "partly, indirectly or in a paid tier"); N nothing
found in the documents read. MATAA is an Octave toolbox without a user interface: P there means that MATAA supplies
the building block and the user adds a few lines of plain Octave; N means the user would have to write the method.

## Marks

| Program | Fit, pole-zero | Order tracking | Histogram | Demodulation | Trace math | Adaptive stepped sine | Gain, phase margin | Limits, pass/fail |
|---|---|---|---|---|---|---|---|---|
| Visual Analyser 27.06 | P | N | P | N | Y | N | N | P |
| ARTA, STEPS, LIMP 1.9.8 | N | N | N | N | Y | P | N | N |
| Daqarta 12.0.0 | Y | P | Y | P | Y | N | N | Y |
| REW (V5.40 beta help) | Y | N | N | N | Y | P | N | P |
| SIGVIEW 9.1.0 | N | P (PRO) | Y | P (PRO) | Y | N | N | P |
| SpectraPLUS-SC 5.3.3.5B | N | N | N | P | Y | N | N | Y |
| Multi-Instrument 3.9.17 | N | P | N | P (Standard, Pro) | Y | P | N | P (Standard, Pro, add-on) |
| Smaart v9 | N | N | N | N | P | N | N | P |
| RightMark 6.0 | N | N | N | N | P | N | N | N |
| Spectrum Lab V3.1 | N | N | N | Y | Y | N | N | P |
| Soundcard Oscilloscope 1.47 | N | N | N | N | Y | N | N | N |
| QA40x application 1.224 | N | N | N | P | Y | P | N | Y |
| Open Sound Meter 1.5.2 | P | N | N | N | Y | N | N | P |
| Friture 0.54 | N | N | N | N | P | N | N | N |
| HiFiScan 1.5.2 | N | N | N | N | N | N | N | N |
| MATAA (commit e3450217) | N | N | P | P | Y | P | N | P |

No program documents a loop-gain measurement with an automatic gain- and phase-margin readout; several have only a
Bode or Nyquist display.

## Citations and reasons

**Visual Analyser** (sillanumsoft.org pages for 27.06; legacy change log at sillanumsoft.org/legacy/news.htm).
Fit: P, Auto EQ proposes peak-cut parametric filters to meet a target (en/equalization.html, "Measurement-guided room
equalisation"; en/frequency-response.html, "From response to a parametric proposal"); no poles or zeros. Order: N, no
tachometer, RPM or order analysis in any en_ page or the legacy pages. Histogram: P, each instrument's "statistical
window" shows a histogram of its readings (legacy/news.htm, "2011 version"; en/uncertainty.html, "a sample
histogram"), not of the samples. Demodulation: N, the generator makes AM (en/generator.html) but nothing demodulates.
Trace math: Y, "algebraic channel combinations" (en/uncertainty.html, "Voltmeter RMS budget"); A−B and B−A spectra and
A/B transfer functions (legacy/news.htm, "VA 2007"). Adaptive stepped sine: N, the distortion sweep has fixed step,
level and settling (en/distortion.html); the ZRLC "Capt. auto" steps on a fixed grid (en/zrlc.html). Margins: N.
Limits: P, MATCH, CHECKING and ALARM states from thresholds on detector scores (en/neural-analyser.html), single
readings, no masks on traces.

**ARTA, STEPS, LIMP** (user manuals 1.9.8, December 2024; printed page with the 0-based PDF index). Fit: N, the only
pole hits are Butterworth band filters; LIMP's L2R, L3R, L2RK and Thiele-Small fits (LIMP pp. 31–42) belong to the
Thiele-Small row. Order: N. Histogram: N. Demodulation: N, only the internal amplitude demodulation of the DIN IMD
measurement (ARTA p. 49, idx 48). Trace math: Y, Subtract overlay, Subtract from overlay, Power average, Merge (ARTA
§6.1.5, p. 102, idx 101); Scale by an expression (ARTA §5.6, p. 91, idx 90); Add and Subtract overlay impedance (LIMP
p. 13, idx 12). Adaptive stepped sine: P, STEPS raises the level in fixed steps at each frequency until a THD limit
(STEPS §3.4, pp. 48–50, idx 47–49); resolution and transient time are fixed (p. 47). Margins: N. Limits: N.

**Daqarta 12.0.0** (daqarta.com help pages). Fit: Y, the EQ_Curve mini-app computes a transfer function from poles and
zeros entered by the user (dw_0o0q.htm; announced in the 8.00 notes, dw_0rjj.htm); it synthesises, it does not fit.
Order: P, an RPM mode of the frequency counter (dw_kkrr.htm) and a CPM axis (dw_0xcc.htm); no order spectra or tracks.
Histogram: Y, "Waveform Amplitude Histogram" (dw_0vhh.htm). Demodulation: P, "Decimate Demodulate" shows an envelope
(dw_0xpp.htm); the Phase_Meter's phase plotter (dw_0o0p.htm; PM self-test in 12, dw_0rrr.htm); no FM. Trace math: Y,
Diff_Chan (dw_0o0d.htm), macro array math (dw_0omm.htm), Average Subtract (dw_0v0d.htm). Adaptive stepped sine: N,
fixed steps and time per step (dw_0att.htm, dw_ee0s.htm). Margins: N. Limits: Y, Spectrum Limits with PASS or FAIL
(dw_0sll.htm, dw_0l0s.htm); formerly Pro, free in 12.

**REW** (V5.40 beta help, https://www.roomeqwizard.com/betahelp/help/html/). Fit: Y, modal analysis of the impulse
response with frequencies, amplitudes and decay rates, a pole-zero plot, filter optimisation and "Generate measurement
from filters" (eqwindow.html); a component model fit for inductors and capacitors (graph_splphase.html). Order: N.
Histogram: N. Demodulation: N. Trace math: Y, trace arithmetic (arithmetic.html); a math channel in the scope
(scope.html). Adaptive stepped sine: P, "If distortion limit hit try smaller step" refines the level step near a
distortion limit; frequency steps fixed at 1–96 per octave (spectrum.html, "Stepped sine distortion"). Margins: N.
Limits: P, pass/fail through the REST API with a user's script (api.html, "API usage examples"; example
github.com/audiomacgyver/rew-iqc); automated sweeps through the API need Pro.

**SIGVIEW** (user manual 9.1.0; sigview.com/versions.htm). Fit: N, only a damping coefficient from the half-power
bandwidth (p. 141). Order: P, Y in PRO: order analysis with an RPM signal (p. 127), order functions in the signal
calculator (p. 84), tacho signal to RPM (p. 138). Histogram: Y, probability distribution and histogram (pp. 108–109).
Demodulation: P, Y in PRO: envelope by Hilbert or local maxima (p. 141) and instantaneous frequency (p. 143), Julia
tools, PRO only by the edition table. Trace math: Y, Signal Calculator with free expressions (pp. 80–87). Adaptive
stepped sine: N, no stepped sine. Margins: N, Bode and polar plots without margins (contents, p. 134). Limits: P,
critical value ranges on single readings with actions and log (pp. 189–191).

**SpectraPLUS-SC 5.3.3.5B** (help at https://www.spectraplus.com/SC_help/). Fit: N. Order: N, tachometer and order
analysis only in the separate SpectraPLUS-DT (FeaturesAndSpecifications.htm, "Compare Editions"). Histogram: N.
Demodulation: P, "Compute Envelope Using Hilbert Transform" (1289_k5.htm) and PerformHilbertTransform() in the COM API.
Trace math: Y, composite overlays as an average or a difference (1289_k3.htm). Adaptive stepped sine: N, fixed steps
(hs745.htm, hs515.htm). Margins: N. Limits: Y, alerts comparing spectra with overlays (hs432.htm; 5.3.0.14) and test
limits on THD+N against frequency, option /06 (hs745.htm); whether Alerts is a paid option is not stated.

**Multi-Instrument 3.9.17** (manual, 517 pages; licence table at virtins.com/multi-instrument.html). Fit: N. Order: P,
the fundamental for THD can follow an RPM reading from a tachometer, "its applications include order tracking"
(p. 48 item 14, p. 275); no order spectrum; RPM meter in Standard and Pro. Histogram: N. Demodulation: P, Y in
Standard and Pro: AM, FM and PM by Hilbert transform (§2.6.2.8.2.2, pp. 125–127). Trace math: Y, A+B, A−B, A×B in the
oscilloscope (§2.5.5, p. 85); UDDP formulas in Pro (pp. 470–471). Adaptive stepped sine: P, by a user-written Device
Test Plan with variables, OPT and branching (pp. 408–424), a paid add-on; the built-in stepped tests hold the
amplitude (p. 448). Margins: N, Bode plot only. Limits: P, Y in Standard or Pro or with the add-on: reference curves as
limits (pp. 165–166) and a pass/fail test (§8.8.2, p. 448).

**Smaart v9** (LE and SPL user guides 9.1, v8.5 guide, release notes to 9.6.4). Fit: N (Smaart Data Modeler, a separate
product, not read). Order: N. Histogram: N, the impulse-response "Histogram" is a bar chart of RT60, EDT, C or D/R per
band (v8.5 guide, PDF pp. 166, 172). Demodulation: N. Trace math: P, dB or power averages of traces with optional
coherence weighting (LE guide p. 49); no add, subtract or divide. Adaptive stepped sine: N. Margins: N. Limits: P,
alarms on a single metric, logged (SPL guide p. 32; Suite and SPL editions).

**RightMark Audio Analyzer** (6.0 User's Guide, 2007; news archive). Trace math: P, a subtraction of frequency responses
in 4.3 (news, 25 Nov 2002), not described in 6.0. Adaptive stepped sine: N, levels set by hand (guide p. 9). Limits: N,
only a "verbal mark" (guide p. 2). The other rows: N.

**Spectrum Lab** (help pages at qsl.net/dl4yhf/speclab, V2.96 or later; program V3.1 b3). Fit: N, FFT, IIR and FIR
filters by coefficients (filters.htm). Demodulation: Y, AM, FM and PM demodulators in the DSP blackbox (circuits.htm);
wideband FM (settings.htm). Trace math: Y, CH1 − CH2 (settings.htm), reference subtraction (refcurve.htm),
interpreter expressions (interpr.htm). Limits: P, IF–THEN conditional actions on each spectrum (perisced.htm); no
built-in masks. The other rows: N.

**Soundcard Oscilloscope 1.47** (manual, November 2019). Trace math: Y, sum, difference or product of the channels
(§3.1.4, p. 3) and the transfer function channel 2 over channel 1 (§3.5, p. 8). Adaptive stepped sine: N, continuous
sweep only (§3.8, p. 9). The other rows: N.

**QA40x application** (user manual Rev 1.20, February 2022; wiki; release notes 1.160 to 1.224). Fit: N, the Filter
Explorer reports peak, −3 dB points, Q, ripple and roll-off (wiki "Filter-Explorer"). Demodulation: P, the Wow and
Flutter visualizer plots the frequency of each cycle over time and its spectrum (wiki; release 1.223): FM only. Trace
math: Y, L−R in the oscilloscope (releases 1.193, 1.194) and the right channel as reference (manual p. 28). Adaptive
stepped sine: P, the generator level for a target power from one probe of the gain at 1 kHz (releases 1.211, 1.215);
no regulation per step. Limits: Y, mask files with pass/fail display (manual pp. 28–29; release 0.986) and a REST
MaskTest (release 1.154). The other rows: N.

**Open Sound Meter 1.5.2** (source at tag v1.5.2; "Overview v1.5" slides). Fit: P, Filter and Equalizer sources
synthesise filter responses by type, frequency and Q (src/meta/metafilter.cpp, lines 23–34); no poles, zeros or
fitting. Trace math: Y, Math source with summation, subtraction, average, minimum, maximum, difference and apply over
2–10 sources (slide 33; src/source/union.h, lines 41–42). Margins: N, an experimental Nyquist plot (slide 66). Limits:
P, a target trace with a tolerance band (slide 63), no pass/fail. The other rows: N.

**Friture 0.54** (source at tag v0.54). Trace math: P, only log(ch2) − log(ch1) in the dual-channel mode
(friture/spectrum.py, lines 168–169). Histogram: N, histplot.py is the octave bar plot. The other rows: N.

**HiFiScan 1.5.2** (source, commit 0597626f; README). All rows N; h_inv() designs an inverse FIR correction, not a
rational model.

**MATAA** (repository at commit e3450217). Fit: N, only loudspeaker impedance models. Histogram: P, Octave's hist() on
data from mataa_audio_record. Demodulation: P, mataa_signal_analytic.m returns the analytic signal (envelope by abs;
phase and frequency by the user). Trace math: Y, Octave arithmetic on MATAA vectors, mataa_convolve.m and
mataa_deConvolve.m. Adaptive stepped sine: P, an Octave loop around mataa_measure_HD_noise with amplitude and settling
arguments. Limits: P, the user compares a response from mataa_measure_IR with a mask. Order and margins: N.

## Documents added beyond the earlier research records

Daqarta 12 help pages at https://www.daqarta.com/NAME.htm (first 12 hexadecimal digits of SHA-256): dw_0o0q
cd9a5d4062ae, dw_0xpp c6ae42b67ea5, dw_0xcc 372fcffff73c, dw_kkrr 32cadb92df41, dw_0att 4a892ad21564, dw_ee0s
8c511a4c0343, dw_0omm 35e56cbad89d, dw_0o0d 27c2775dc044, dw_0v0d b69e93149ebb, dw_0sll 157eeb0840fd, dw_0l0s
4acd44aa7e0a, dw_0oee c61117a80591; dw_0o0p (not hashed).

SpectraPLUS-SC help pages at https://www.spectraplus.com/SC_help/NAME.htm: 1289_k3 ba8e1e35d3e6, 1289_k5 616c5712c252,
hs432 fa889ff5fdbc, hs515 5829eb7b1c05, hs745 31772470b69d, transfer_functions c0e6efbbab36, data_logging
cee8ea4defa3; site pages ProductOptionsSC 429f60548f0b, FeaturesAndSpecifications 8dc426a81aa2,
FeaturesAndSpecifications_SC 718eeec7e74a.

Virtins product page with the licence table, https://www.virtins.com/multi-instrument.html, 8728c27af6a7; RightMark
news archive, https://audio.rightmark.org/news_archieve.shtml, db9e65c46847; Smaart release notes,
https://support.rationalacoustics.com/support/solutions/articles/150000069197, a4559f9f5f63; What's New in Smaart,
https://support.rationalacoustics.com/support/solutions/articles/150000181439, 8c9f13f5eb09.

Documents already among the sources and read further for these rows: REW betahelp/arithmetic.html; SIGVIEW manual
pp. 138, 189; STEPS manual pp. 25, 47–50; Multi-Instrument manual pp. 85, 125–127, 165–166, 275, 408–424, 448; Smaart
SPL guide p. 32, LE guide p. 49, v8.5 guide's histogram pages; the QA40x Filter-Explorer and Wow-and-Flutter wiki pages
and release notes; Open Sound Meter targettrace.cpp and slides 33, 63; Friture histplot.py and spectrum.py; MATAA
mataa_signal_analytic.m, mataa_hilbert.m and mataa_measure_HD_noise.m.
