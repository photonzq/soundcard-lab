# A manual for soundcardlab: the outline and the table of contents (draft)

The program's knowledge is written down, but for its builders: the design log (`notes/framework/framework_plan.md`, 173
sections, numbered up to Eq. 571, Table 399, Figure 498) records each feature in the order it was made, with the designs
that were not chosen, the user's decisions and the checks; the interface note (`notes/framework/interfaces.md`, 42
sections) states what every control and message does, for those who implement them; and the pages' information bubbles
(180 in the pages' HTML, more built by their scripts, about 1600 MathML formulas) explain each control in a few lines. A
user who wants to know how to take a measurement, and exactly what the program computed, has to read all three and work
out which of several sections still holds. This note proposes a manual that gathers the current state of each topic in
one place: how to use each page, and the mathematics behind every reading, at least as detailed as the notes are now. It
is a draft for the user's decisions; nothing here is written yet, and the choices in Section 6 are the user's. Section 7
names the chapters that the topics of the design log's later sections join.

## 1. What the manual is for, and what it leaves out

The manual is for a person who measures with the program: someone who connects an interface, sets the pages and reads
the results, and who wants to know what each number means, how it was computed, how far it can be trusted and why a
default is what it is. It is also the reference a reader of the program's files needs: the CSV columns, the presets,
the recordings, the REST interface.

It describes the program as it is. The history of a feature, the designs that were not chosen, the user's decisions as
decisions, and measurements that only document a build stay in the design log. Where the log revised itself (the
cross-spectrum in Sections 85, 101 and 145; the curve fit in Sections 34, 111 and 113 to 121; the STI in Sections 106,
109 and 125), the manual states the result once. Where a result depends on a measured property of hardware (the
E2x2's slips, the built-in loudspeaker's coupling), the manual gives the procedure and the reasoning, and quotes the
measurement only as an example.

The mathematics is written out in full, in the notes' own way: each quantity defined beside its use, each equation
with its inputs, the substitution for the defaults, and the result; the estimators' bias and variance where the notes
give them; and every source cited to the figure, equation or page, as the design log does.

## 2. The structure in four parts

**Part I, Getting started,** takes a new user from the package to a first measurement and explains the ideas every page
shares: full scale, the level limit, the active channels, the output-to-input offset, the filtered and the raw input.

**Part II, The pages,** has a chapter for each page and pop-up window, in the order of the navigation bar. Each chapter
gives what the page is for, its panels and controls, the readings and their units, the usual procedures step by step,
and what spoils a measurement, and points to the chapter of Part III that derives each reading.

**Part III, The theory of the measurements,** has a chapter for each kind of computation, in the order a signal meets
them: sampling and time, the spectrum, two channels, distortion and noise, the lock-in, the frequency response, the
curve fit, room acoustics, impedance, meters, filters, generation, calibration. These chapters carry the equations.

**Part IV, Reference,** holds the file formats, the remote interface, the limits and defaults, the command-line options
and the troubleshooting; the appendices hold procedures, notation, the bibliography and a map from each manual section
to its sources, so that the manual can be kept up to date.

## 3. The table of contents

Each entry names the sources the text is to be compiled from: `P` is the design log (`framework_plan.md`) with its
section and equation numbers, `I` the interface note (`interfaces.md`), `B` the information bubbles of the page named,
and other notes by name. The equation counts are those of the design log's sections.

### Front matter

- **About this manual.** Who it is for; how Parts II and III refer to each other; the conventions: levels in dBFS
  against a full-scale sine unless stated, dBV and dBu after calibration, frequencies in Hz, the sample rate $f_s$, the
  engine index $n$, equations numbered within each chapter.
- **Safety of the output.** The level limit set when the engine starts, the gain limit of the pass-through, howling
  through the air, and loudspeakers and headphones driven by test signals. Sources: P18 ("The output drives real
  loads"), P30.4 and P30.8, I23.

### Part I. Getting started

1. **Installing and starting the program.** The release package and its launcher on Windows and Linux; the browser
   page; the gateway's port and several copies on one computer; shutting down. What the program keeps on the
   computer, and how to remove it when uninstalling or reinstalling: the data folder with its `settings` folder
   (the interface picked last and the active channels, P185), the engine's and the recorder's small files, the
   firewall rule, the browsers' storage, and the input gains the engine sets, as the packages' README files give
   them. Sources: `README.md`, `BUILDING.md` ("A package to redistribute"), P38, P141, P148, P185,
   `packaging/README-windows.txt`, `packaging/README-linux.txt`.
2. **A first measurement through a loopback cable.** Scope and spectrum of a 1 kHz tone, its THD and noise, step by
   step. Sources: B index, `frontend/README.md`.
3. **The audio interface and the Settings dialog.** The gear on every page: device, driver (WASAPI shared and exclusive,
   ASIO, ALSA), sample rate, buffer, the active input and output channels, the input's gain and microphone controls,
   display settings; a lost device and Reopen; an engine without a device. Sources: P61, P62, P68, P78, P110, P145.10
   to 145.13, I28, I41, I8.12, `engine/README.md` ("Drivers").
4. **Ideas every page shares.** Full scale and dBFS; the level limit; the three processes (engine, gateway, pages) and
   what each owns; the filtered and the raw input ring; the output-to-input offset $\Delta$ and the latency; results
   while a measurement runs; the header's status line and Stop output; presets; the absolute time in every CSV. Sources:
   P1, P2, P18, P24.3, P27.2, P56, I1, I8.3, I37.

### Part II. The pages

5. **Scope and spectrum (the main page).**
   - 5.1 The scope: trigger, persistence, the triggered average. Sources: I11.1, I24, P52.1 and 52.2, P81, B index.
   - 5.2 The spectrum: FFT length and window, averaging (latest frame, linear, exponential, peak hold, vector), the
     cross-spectrum row, band power, density units, the linear level axis. Sources: I8.7, I11.2, I14, P51.2 and 51.3,
     P60, P96, B index.
   - 5.3 The spectrogram and its slices. Sources: P51.4, B index.
   - 5.4 The measurements: THD, THD+N, SINAD, noise, the J-test reading, rise time and pulse figures. Sources: I18,
     P21, P51.5, P87.6, B index.
   - 5.5 The tone generator, the signal sources and bursts as the main page shows them; the engine and events panels.
     Sources: I8.1, I8.6, I8.8, B index.
6. **The pop-up windows.**
   - 6.1 X–Y: one input against another, equal scales, persistence. Sources: I33, P76, B xy.
   - 6.2 The 3D waterfall. Sources: I35, P80, P142, B waterfall.
   - 6.3 The zoom spectrum: centre and span, average, display, 3D view. Sources: I40, P99, P140, B zoomspectrum.
7. **The generator.**
   - 7.1 The block diagram: rows, outputs, the sum and the level limit; the preview and its measurements.
   - 7.2 The source kinds: sine and tones, multitone and the standard two- and three-tone signals, noise, sweeps,
     periodic noise and MLS, DC, square and pulse, arbitrary tables, file playback, pass-through, control output.
   - 7.3 A filter on each source; modulation on the rows; bursts.
   Sources: I8.1, I12, I23, I25, I42, P18, P31, P48, P100, P105, P119, P123, P126, B generator.
8. **The lock-in.** Demodulators and their references; time constants and the output rate; the strip chart; the
   output-to-input offset and auto phase; feedback through the fast demodulator, the controller and the PLL; the
   history behind Save CSV. Sources: I16, P22, P24, P54, P58, P59, P92, B lockin.
9. **The frequency response (FRA).**
   - 9.1 Measurement setup: the stepped sine with one input or two; the impulse methods (synchronised sweep, linear
     sweep, periodic noise, MLS, external trigger); levels, dwell, settle, the automatic level.
   - 9.2 The measurements list: normalisation at 1 kHz, stored responses, difference and ratio, limit lines.
   - 9.3 The plots: gain, phase, group delay, coherence, SNR, distortion and harmonics; loop margins; the Nyquist
     pop-up.
   - 9.4 The impulse gate; room acoustics; decay views; speech intelligibility (STI).
   - 9.5 The curve fit: the dialog, the tables, the synthesized curves, the export for MATLAB and Python.
   - 9.6 Automatic refinement and the delay kept for stepped runs.
   Sources: I13 (all subsections), I21, P28, P40, P45 to 47, P51.6 and 51.7, P88 to 90, P106, P108, P111, P113 to
   122, P125, P143, P144, P146, B fra.
10. **Sweeps.** The general sweeper: what is stepped, what is measured, the stop rules, the received level, the plots,
    level sweeps of distortion and of the other quantities. Sources: I26, P33, P35, P90.3, P108.6, B sweeps.
11. **Impedance and loudspeaker parameters.** The fixture, series and shunt modes, the fixture calibration sets (open,
    short, load), the result and its files, the spot readings, the Thiele–Small panel. Sources: I13.1, I22 (units),
    `impedance_plan.md` Sections 4, 5, 7, `calibration_file_format.md` Section 3, B impedance.
12. **Meters.** The readings (level, rms, peak, frequency and note, periodicity, RPM, sound level with its weightings),
    the trend plot and its log, the histogram of the samples. Sources: I19, I29, P23, P42, P55, P93, P131, P136, P138,
    B meters.
13. **Correlation.** The entries (autocorrelations, pairs of inputs, outputs with inputs), Inv. and PHAT, the record
    and the estimators, the averaging, the peak and the region. Sources: I41, P145, B correlation.
14. **Filters.** The input filter (high- and low-pass families and orders), imported coefficients, the channels and
    presets, the readouts (magnitude, phase, group delay, impulse and step responses). Sources: I20, I32, P27, P32, P64,
    B filters.
15. **Calibration.** Outputs (volts per full scale), inputs, sound pressure from a calibrator, response curves and
    equalisers, the calibration file, the input reading averaged over seconds and the DMM's peak-to-peak value, the
    volume settings, compensation. Sources: I22, P29, P95, P97, P130, `calibration_file_format.md` Section 4,
    B calibration.
16. **Files.** Snapshots, Start saving and Stop saving, current results as CSV, the data folder, recordings, presets,
    calibrations, fixture sets, the user's own files. Sources: I8.2, I36, P56, P86, P97, B files.
17. **Recording.** The Record panel and the recorder, recording on a trigger, reading a recording back. Sources:
    `gateway/recorder/recording_guide.md` (Sections 1 to 4, 7, 12), I15, `recording.md` Sections 6 and 7.

### Part III. The theory of the measurements

18. **Sampling, time and the output-to-input offset.**
    - 18.1 One index for every sample; the time of a sample (P4, Eq. 3 to 5; P5, Eq. 6 to 8; I37.3).
    - 18.2 Latency of capture and render (P17, Eq. 11 to 13; P18, Eq. 14 to 16; P30.1, Eq. 83 and 84).
    - 18.3 The offset between output and input, and what zero phase means (P24.3 and 24.4, Eq. 43 to 46; P24.6; P89.3,
      Eq. 328 to 332).
    - 18.4 Clocks, drift and a time channel (P44, Eq. 145 to 153, 429, 431, 432).
    - 18.5 Decimation and aliasing (P26, Eq. 50 to 56; P99.4, Eq. 373 to 376).
19. **The spectrum.**
    - 19.1 The DFT, its scaling to dBFS, and a tone on a bin centre (P21, Eq. 22; I11.2).
    - 19.2 Windows: equivalent noise bandwidth, scalloping, sidelobes; HFT144D and the flat-tops whose ends do not step
      (P63, Eq. 245 to 250; P84, Eq. 315 to 317).
    - 19.3 Averaging: linear, exponential and its equivalent number of averages, by duration, peak hold, vector and
      triggered (I14.3 to 14.5; P52, Eq. 208 to 216).
    - 19.4 Density units and band power (P60, Eq. 242 to 244; P51.3, Eq. 197 and 198); clipped frames left out (P51.2,
      Eq. 195 and 196).
    - 19.5 The linear level axis (P96, Eq. 360 to 367).
    - 19.6 The spectrogram, the waterfall's geometry and the scope's persistence (P80, Eq. 295 to 302, 369; P81,
      Eq. 303; I24).
    - 19.7 The zoom spectrum: demodulation, decimation and the fine transform (P99, Eq. 370 to 378; I40.1).
20. **Two channels: cross-spectrum, coherence and correlation.**
    - 20.1 Why two channels lower the floor (I14.1, I14.2).
    - 20.2 Unequal gains and polarity (P85, Eq. 318 to 322); overlapping frames in the count (P101.2, Eq. 401 to 404).
    - 20.3 The correlation: circular and linear estimators, their normalisations and lag ranges (P145.2 and 145.4,
      Eq. 526 and 527; P51.1, Eq. 189 to 194; P91, Eq. 340 to 342; P101.1, Eq. 400).
    - 20.4 The phase transform (PHAT) and the delay between two inputs (P101.3, Eq. 405; I41; B correlation).
21. **Distortion and noise.**
    - 21.1 THD, THD+N, SINAD, ENOB and the noise figures (P21, Eq. 17 to 21, 24); the floor the analysis sets (Eq. 23).
    - 21.2 Intermodulation and multitone signals (P21; P123, Eq. 487 and 488).
    - 21.3 Coherent THD as a lock-in at each harmonic; the meters' harmonic fit (P82, Eq. 304 to 314).
    - 21.4 Distortion against level and frequency (P28.2, Eq. 72 to 74; P33, Eq. 100 to 106; P35, Eq. 113 and 114).
    - 21.5 The J-test: Dunn's samples and the reading of its lines (P48.3, Eq. 186 to 188; P87, Eq. 323 to 326;
      `jtest_protocol.md`).
22. **The lock-in.**
    - 22.1 Demodulation and the four references (P22, Eq. 25).
    - 22.2 The filters: bandwidth, noise and settling; the output rate (P22, Eq. 26 to 30; I16.1, I16.7).
    - 22.3 The phase-locked loop and its frequency (P22, Eq. 31 and 32; P92, Eq. 343 to 345).
    - 22.4 Latency, feedback and the loop through the interface (P17, Eq. 12 and 13; P24.1, Eq. 41 and 42; I16.6).
    - 22.5 Auto phase (P58, Eq. 239 to 241) and the statistics of the history (P103, Eq. 415 to 417).
23. **The frequency response.**
    - 23.1 The stepped sine with one input: the pilot, the fractional delay and the reference (I13; P24.6; P89).
    - 23.2 The stepped sine with two inputs: $H_1$, $H_2$ and the coherence from four segments, and its bias (I13).
    - 23.3 The dwell for each point (P90, Eq. 335 to 339).
    - 23.4 The impulse methods: the synchronised logarithmic sweep, the linear sweep, periodic noise and MLS, and the
      averaged periods (I13; P40, Eq. 124 to 129).
    - 23.5 Harmonic responses from a synchronised sweep, and why they lie ahead of the linear response (P46, Eq. 164 to
      173; P102, Eq. 407 to 414; I13.3).
    - 23.6 The signal-to-noise ratio of a measured response, by method (P45, Eq. 154 to 163).
    - 23.7 Gating, normalisation at 1 kHz (P88, Eq. 327; P115, Eq. 471), group delay and loop margins (P28.1, Eq. 67
      to 71), Nyquist and Nichols plots (P51.6, Eq. 203 and 204), stored responses and limits (P51.7, Eq. 205 to 207).
    - 23.8 Automatic refinement (P108, Eq. 440 to 444) and the automatic level (P143, Eq. 523 to 525).
24. **The curve fit of poles and zeros.**
    - 24.1 The rational model in $s$ and the delay (P34, Eq. 107 to 112).
    - 24.2 Levy's linearised problem, reweighted, in polynomials orthonormal over the data (P111.2 and 111.3, Eq. 449 to
      455).
    - 24.3 The order judged against each point's noise (P111.4 and 111.5, Eq. 456 to 459; P118).
    - 24.4 The delay fitted from the phase's slope and from three starts; stable poles (P111.6, Eq. 460; P118, Eq. 474
      and 475; P120, Eq. 476).
    - 24.5 The tables' three forms and the synthesis (P111.7, Eq. 461 to 464); a fit relative to a reference (P114,
      Eq. 470); a deleted root (P117, Eq. 472 and 473).
25. **Room acoustics and speech intelligibility.**
    - 25.1 Octave bands, Lundeby's truncation, Schroeder's integration, the reverberation times, clarity, definition and
      centre time (P47, Eq. 174 to 177).
    - 25.2 Their scatter and bias, and the tolerances (P47, Eq. 232 to 236).
    - 25.3 Decay views: the cumulative spectral decay, the sliding window and the burst decay (P122, Eq. 479 to 486;
      I13.10).
    - 25.4 The speech transmission index: the modulation transfer, the levels, the octave filters, the test noise
      (P106, Eq. 433 to 439; P109, Eq. 445; P125, Eq. 489 to 491; I13.6).
26. **Impedance and the loudspeaker's parameters.**
    - 26.1 The measurement in two equations; series and shunt modes (`impedance_plan.md` Sections 1 and 5).
    - 26.2 Calibration with open, short and load; the error budget and the choice of $R$ (`impedance_plan.md`
      Sections 5 and 6; `calibration_file_format.md` Section 3).
    - 26.3 Thiele–Small parameters: the three-point method, the model fit, added mass and closed box. The mathematics is
      at present only in the code (`gateway/src/ts_params.h`, `ts_params.cpp`) and a few lines of I13.1; P49 is a
      pointer. This section has to be written from the code and its sources.
27. **Levels, meters and statistics.**
    - 27.1 The meters' figures and intervals (P23, Eq. 33 and 34; I19.1).
    - 27.2 Sound level: frequency and time weightings (P23, Eq. 35 to 39) and the calibration offset (Eq. 40).
    - 27.3 The input reading averaged over seconds, its standard error, and the DMM's peak-to-peak value (P95, Eq. 356
      to 359, 379 to 389).
    - 27.4 The histogram's statistics (P42, Eq. 135 to 142).
    - 27.5 Frequency readings: the peak frequency, the note and its cents, periodicity and RPM (P93, Eq. 346 to 353).
    - 27.6 Rise time, overshoot, pulse width and duty cycle (P51.5, Eq. 199 to 202).
28. **Filters.**
    - 28.1 The input filter's families, orders and corners, in 64-bit arithmetic; a change as a break (P27, Eq. 57 to
      66).
    - 28.2 Filters that cut and boost, and a map of their poles and zeros (P32, Eq. 96 to 99).
    - 28.3 The generator's filters, exact on a periodic source; the graphic equaliser; an FIR from a wanted response
      (P31, Eq. 86 to 95).
    - 28.4 Imported coefficients and the general FIR, and what it costs (P64, Eq. 251 to 257; P71).
29. **Signal generation.**
    - 29.1 Every output frame a function of its index; phase-coherent sources (P18; I8.6, I8.10).
    - 29.2 Sweeps, noise, MLS and multitone signals; crest factor and level as peak or rms (I13; P40.4, Eq. 129; P123).
    - 29.3 Band-limited edges and pulses; the BLEP; what folds back (P126, Eq. 492 to 495; P127; P128, Eq. 496).
    - 29.4 Arbitrary tables and file playback (P48, Eq. 180 to 185).
    - 29.5 Modulation: amplitude, phase and frequency; their lines and their limits (P100, Eq. 390 to 399; P105,
      Eq. 425 to 430; P129, Eq. 497; I42).
30. **Calibration in physical units.**
    - 30.1 Volts per full scale for each channel (P29.2, Eq. 75 to 78) and sound pressure (P29.3, Eq. 79).
    - 30.2 Compensation of the response curves (P29.4, Eq. 80 and 81); units on the other pages (Eq. 82; I22.6).
    - 30.3 A ratio's unity input and the Match reference (P130, Eq. 498 to 507).
    - 30.4 The calibration file's quantities (`calibration_file_format.md`, its 11 equations).
31. **The pass-through and the control outputs.** The latency from jack to jack, howling through the air and the gain
    limit, the control outputs' scale (P30, Eq. 83 to 85; P30.8; I23).
32. **The X–Y display and colour grading.** Equal scales, the ranges, the colour grading and the persistence count
    (P76, Eq. 276 to 281, 284 and 291).

### Part IV. Reference

33. **Presets.** The file, its sections and paths, device names as patterns. Source: `preset_file_format.md`, I36, P86,
    P147.
34. **Calibration files.** Source: `calibration_file_format.md`.
35. **CSV files.** Each file's columns and header, the time lines (I37), the trace CSVs (I8.2), the exports of the
    pages.
36. **Recordings.** The files, the sidecar, reading them in Python and MATLAB, exporting to WAV and HDF5, the absolute
    time of a sample. Source: `recording_guide.md` Sections 4 to 11.
37. **Remote control.** The REST interface and its examples (I39, P50, `frontend/examples/`); the scripts exported for
    MATLAB and Python (I13.9, P113, P116, P121); the announcement on the network (P112); a web server in front of the
    gateway (P79).
38. **Limits and defaults.** Every limit a user can hit and why it is there (P57, `limits_review.md`, the design log's
    Table 18 of parameters and the tables of settings left to the user in each design section).
39. **Command-line options.** The engine's, the gateway's and the launcher's options (`engine/README.md`,
    `gateway/README.md`, P89.9, P148).
40. **Troubleshooting.** A lost device; slips of the alignment and runs of exact zeros (P69, P70, P77, I34); a stalled
    render thread and the console log; the messages the pages show and what to do.

### Appendices

- **A. Procedures.** Taking the J-test (`jtest_protocol.md`); the slip test of an interface (P70; `e2x2_frame_drops.md`
  Section 5); the gain stability of a loopback with the lock-in, as a worked example (`gain_stability.md`).
- **B. Notation.** Every symbol with its unit and the chapter that defines it.
- **C. Comparison with other analysers.** Optional: what the program does that HP's dynamic signal analysers, the
  SR785 and the surveyed programs do, and where it differs (P20, P25, `hp_dsa_comparison.md`).
- **D. Bibliography.** The design log's sources (about 255 citation keys) and those of the other notes, each cited to
  the figure, equation or page.
- **E. Source map.** Each manual section against the sections and equations of the notes it was compiled from, so that
  a later change to a note shows which manual section to update.

## 4. Where the sources are thin or missing

Most chapters can be compiled from text that exists; a few cannot.

- **Thiele–Small parameters (Section 26.3).** The design log's Section 49 is a pointer of 51 lines; the method, the
  model and the added-mass and closed-box formulas are written only in `gateway/src/ts_params.h` and `ts_params.cpp`.
  The section has to be derived from the code and checked against LIMP's and REW's documentation, which the code
  cites.
- **The stepped sine with one input (Section 23.1).** The pilot, the fractional delay from the cross-spectrum's phase
  slope and the polarity rule are stated in prose in I13, without equations; P24.6 and P89 hold parts.
- **The main page's measurements (Section 5.4 and Chapter 21).** The figures are defined in P21 (Eq. 17 to 24), but
  the gateway's computation of them is described in I18 in a few paragraphs; the windows, bands and harmonic counts the
  page uses need collecting from I18 and the bubbles.
- **Usage procedures.** No page except the recorder has a step-by-step guide. The procedures in Part II (a first
  measurement, a calibration followed by a reading in volts, an impedance sweep followed by the Thiele–Small panel) are
  new text.
- **Defaults and their reasons.** They are spread over the "settings left to the user" tables of many sections and the
  limits review; Chapter 38 gathers them for the first time.

## 5. How large the manual would be

The design log's sections that Part III draws on hold 427 of its numbered equations up to Section 148, and Sections 149
to 173 add Eq. 531 to 571, some of them to Part III (Section 7); `impedance_plan.md` (35), `calibration_file_format.md`
(11) and `jtest_protocol.md` (7) add 53, and the interface note's inline formulas (about 2100) define much of the rest.
Part III at parity would therefore carry roughly 450 to 480 displayed equations, fewer where several sections derive the
same quantity. The design log's text on these topics is about 350,000 words, of which the history, the cases and the
checks are a large share; the manual's Part III would be a fraction of that, and Parts I, II and IV mostly new text
compiled from the interface note and the bubbles.

## 6. Choices for the user

These are the user's to make. Each is stated with how each option works and what follows from it; the labels M1 to M9
are for the answers. Where one option is suggested, the reason is given, and the choice stays the user's.

**M1. The form, and where the source lives.** The manual is written once; the options differ in the format of that
source and in the tools that turn it into what a reader opens.

- *M1a, Markdown files in the repository,* one per chapter, with the notes' `$…$` and `$$` math. They read on GitHub,
  which renders that math, and in an editor's preview, with no build step. The equations are numbered by hand with
  `\tag{}` as in the notes, cross-references are links, and there is no single printable book.
- *M1b, LaTeX built to a PDF.* The best typesetting of some 470 equations, with numbering, cross-references and the
  bibliography made by LaTeX itself, in one printable book. It brings a second toolchain, a TeX distribution whose build
  has to keep working; GitHub shows the source, not the book; and every passage compiled from the Markdown notes has to
  be converted.
- *M1c, Markdown as the source, converted by pandoc to a PDF (through LaTeX) and to HTML.* One source in the notes' own
  form and both outputs: numbering and cross-references by a pandoc filter (pandoc-crossref), citations by pandoc's
  citeproc, and the HTML's math as MathML, which the pages' information bubbles already use and which the browsers the
  program supports render without a script. The cost is a converter and its quirks (tables holding HTML, `\tag{}`
  replaced by the filter's labels) and, for the PDF, a TeX distribution as in M1b.

M1c is suggested if the manual is also to be read from the program (M4b, M4c or M5b), since it gives the HTML that the
gateway can serve and the PDF from one source; M1a otherwise, since it needs nothing the notes do not already use.

**M2. One book or two.**

- *M2a, one manual of four parts.* Every reading in Part II links to its derivation in Part III within the same book.
  The book is long: Part III alone carries some 450 to 480 displayed equations (Section 5).
- *M2b, a user's guide (Parts I, II and IV) and a separate theory volume (Part III).* A user who measures reads the
  guide alone, and the theory volume can be cited by itself; the links between them cross volumes, and two titles carry
  versions to keep in step.

**M3. The equations' numbering.**

- *M3a, within each chapter,* so that (19.3) is the third equation of Chapter 19. A change in one chapter renumbers only
  that chapter, and a number says where its equation stands.
- *M3b, global,* one sequence through the book as in the design log. Inserting an equation renumbers every later one;
  the design log avoids that by adding new equations only at its end, which a manual ordered by topic cannot do.

Either way Appendix E maps each equation to the design log's number. With M1b or M1c the numbers are made from labels by
the tools, so the choice can be changed later at no cost; with M1a they are typed. M3a is suggested, since a manual
grows inside its chapters.

**M4. The information bubbles and the manual.** The pages hold 180 information bubbles in their HTML and more built by
their scripts, with about 1600 MathML formulas.

- *M4a, separate texts.* The bubbles stay as they are and the manual is written beside them: two places to update for
  each feature, which can drift apart.
- *M4b, separate texts, each bubble linking to its manual section.* A bubble keeps its short text and gains a link to
  the section that says more. The manual then has to be reachable from the pages: an HTML manual served by the gateway
  with the pages, as it has served the licences' texts since Section 166, so that the link works without a network and
  on the phone. The manual's anchors become part of the pages' interface.
- *M4c, one source for both.* Each bubble's text is the short form of its manual section, kept in the manual's source
  and copied into the pages by the build: one meaning at two lengths, at the cost of a build step for the pages and of
  moving every bubble's text into the manual's source.

M4b is suggested: it keeps the bubbles short and puts the full derivation one click away, without making the pages'
build depend on the manual.

**M5. Who receives the manual.**

- *M5a, with the notes in the repository only.* Its readers are those who read the repository, and the text may quote
  this computer's measurements and named hardware as the notes do.
- *M5b, shipped with the program,* in the release packages (Windows, Linux and the Android APK) and, with M4b or M4c,
  served by the gateway. Every user has the manual of the version they run; the packages grow by the manual's size, most
  of it its figures; and the text needs the sweep that published files get, with measurements of this computer or of
  named hardware quoted as examples only.

**M6. The figures.**

- *M6a, screenshots of the pages,* taken with the pages' own picture of a plot panel (Section 170), which writes a bar
  with the page, the time and the settings. They show what the user sees, but go stale when a page changes and depend on
  the window's width and the theme (Section 165).
- *M6b, drawn figures only,* made by scripts as the notes' figures are: block diagrams, flow charts and computed curves.
  They are stable and reproducible, but do not show the pages.
- *M6c, both:* screenshots in Parts I and II, where a reader looks for a control, and drawn figures in Part III, where
  the mathematics is. The screenshots are retaken by a script in a headless Edge, as the pages' render checks already
  do, so that one pass renews them all after the pages change.

M6c is suggested, since a user finds a control faster in a picture of the page, and the derivations need figures that do
not age with the pages.

**M7. The platforms.** The program runs on Windows, Linux and, since Section 159, Android, where an app starts the
engine and the gateway and the pages open in a browser on the phone or across the network.

- *M7a, one text with platform notes* where the platforms differ (installing, drivers, sample rates, limits), each topic
  in one chapter with a marked paragraph for each platform.
- *M7b, Windows and Linux in the main text, and the Android app in a chapter of its own* in Part I: the app's screens
  and services, the phone's audio path (AAudio, the input's effects, the rates a device reports) and its limits, which
  have no counterpart on the computers.
- *M7c, a chapter for each platform in Part I,* with the pages' chapters written without reference to the platform.

M7b is suggested: the pages are the same on every platform, and the Android port, which changes most at present, keeps
its changes in one chapter.

**M8. The order of writing.**

- *M8a, by part, Part III first.* The derivations exist in the design log, and the usage chapters point to them; the
  manual helps a user only once Part II follows.
- *M8b, by page.* Each page's Part II chapter is written with its Part III chapter, the most used pages first, so that
  the manual is useful early; a shared theory chapter is written when the first page needs it.
- *M8c, Parts I and II first, Part III after.* A complete user's guide comes early, and its pointers lead to theory
  chapters still to be written.

**M9. Keeping the manual current.**

- *M9a, in the same change as the feature,* as the notes are kept now. The manual never lags, and every session that
  lands a feature also edits it.
- *M9b, a periodic pass from the source map* (Appendix E). Features land without touching the manual, and a pass brings
  the sections the map shows as affected up to date; the manual lags between passes.
- *M9c, at each release.* The manual is brought up to date for each package released, so that each package carries the
  manual of its version (with M5b).

**M10. The built PDF and HTML in the repository.** pandoc builds the PDF and the HTML from the Markdown source (M1c),
and the manual stays with the notes in the repository (M5a).

- *M10a, the source only.* The PDF and the HTML are built locally into a folder that git ignores, as the notes' PDFs
  are; the repository holds the Markdown, the figures' PNGs and the scripts that make them, and a reader without pandoc
  reads the Markdown, which GitHub renders with its math.
- *M10b, the source and the PDF.* The PDF is committed beside the source at chosen points, such as a finished chapter,
  so that a reader opens the book without building it; each committed PDF adds its whole size to the repository's
  history, several megabytes for a book of some hundreds of pages with figures.
- *M10c, the source, the PDF and the HTML.* As M10b, with the HTML as well, which a checkout then reads in a browser.

**M11. The first page.** With the order by page (M8b), the first pair written is one page's chapter of Part II with its
chapters of Part III.

- *M11a, the main page* (scope, spectrum and spectrogram; Chapters 5, 19 and 21). It is the page every user opens first,
  and its theory (the spectrum, the windows, the averaging, distortion and noise) underlies most of the other pages.
- *M11b, the frequency response* (Chapters 9, 23 and 24). The largest page, with the most derivation: the stepped sine,
  the impulse methods and the curve fit, where the design log's text is most spread over revisions.
- *M11c, the lock-in* (Chapters 8 and 22). The program's most distinctive instrument, with a compact theory.
- *M11d, the generator* (Chapters 7 and 29). The stimulus of every measurement, and the most controls of any page.

**M12. The screenshots' theme.** The pages have a light and a dark theme (Section 165), chosen in the gear and kept by
each browser; the screenshots of M6c are taken in one of them.

- *M12a, light,* the pages' default, which also prints well in the PDF.
- *M12b, dark,* as the pages look to a user who chose it.
- *M12c, both:* each screenshot taken twice, the HTML showing the one that matches the reader's theme, which needs some
  HTML beyond pandoc's own, and the PDF the light one; twice the pictures to retake.

## 7. The design log's Sections 149 to 173 and the chapters they join

The table of contents of Section 3 was drawn up when the design log ended at Section 148. The later sections add the
topics below; each joins the chapter named, as the program has it when that chapter is written, with its row in Appendix
E.

- Chapter 1, installing and starting: the browsers, Safari 17 or later (P171); several copies started together, each
  engine holding its instance's lock (P161); the Android app and its package (P159), or a chapter of its own (M7).
- Chapter 3, the audio interface: a Bluetooth device under Windows, with its delay, its clock and its codec (P163).
- Chapter 4, ideas every page shares: low-power drawing with sharp margins (P151, P153); the dark theme chosen in the
  gear (P165); the picture of any plot panel, with the settings and the time in its PNG (P170); the licences shown from
  the Settings dialog (P166).
- Chapter 5, the main page: the scope's trace between the samples, band-limited (P155); a background subtracted from the
  spectrum and the spectrogram (P172).
- Section 6.2, the 3D waterfall: drawn by WebGL2, in perspective (P150, P156, P157).
- Chapter 7, the generator: a knob's step keeps the tone's phase running (P154).
- Chapter 9, the frequency response: the import of FRD and CSV responses (P169); the automatic level's target in the
  page's units (P173); the impulse's excitation beyond Start and Stop and the gate's shading (`fra_impulse_review.md`,
  finding 1).
- Chapter 11, impedance: a ZMA file in place of the device's sweep (P169).
- Chapter 12, meters: the true peak by oversampling, after ITU-R BS.1770 (P155).
- Chapter 13, correlation: one noise on two inputs, its negative lags, and the mean removal (P149).
- Chapters 16 and 17, files and recording: the normalized copy of a recording for listening (P164).
- Part III: in Section 18.2 the Bluetooth link's delay (P163, Eq. 561 to 563); in Chapter 19 the background's mean and
  median and the median's correction (P172, Eq. 568 and 569), the scope's band-limited reconstruction (P155, Eq. 545
  to 553) and the spectrogram's levels in codes of 0.01 dB (P162, Eq. 558 to 560); in Section 20.3 the correlation's
  audit (P149, Eq. 531 to 535); in Section 23.8 the automatic level in the page's units (P173, Eq. 570 and 571); in
  Chapter 27 the true peak (P155); in Section 29.1 the phase-continuous knob step (P154, Eq. 539 to 544); in Chapter
  31 the pass-through's margin under ASIO (P160, Eq. 556 and 557); and in Appendix D the citations of the DSP code
  checked against their sources (P167).

## 8. The user's choices

The user answered M1 to M12 as follows. Each line states the choice and what it means for the manual.

- The manual is Markdown in the notes' own form, built by pandoc to a PDF and to HTML (M1c).
- It is one book of four parts (M2a).
- Its equations are numbered globally through the book, as in the design log (M3b). pandoc-crossref makes the numbers
  from labels, so an inserted equation renumbers the later ones at the next build; Appendix E maps each to the design
  log's number.
- The information bubbles stay separate texts (M4a): a feature that changes a page updates its bubble and its section of
  the manual.
- The manual stays with the notes in the repository and is not shipped with the packages (M5a); it may quote this
  computer's measurements and named hardware as the notes do.
- Parts I and II have screenshots of the pages, retaken by a script in a headless Edge, and Part III has drawn figures
  (M6c).
- Windows, Linux and Android share one text, with a marked paragraph where they differ (M7a); the Android topics of
  Section 7 join Chapter 1 and the chapters they concern as such paragraphs, not a chapter of their own.
- The manual is written page by page, each page's chapter of Part II with its chapters of Part III (M8b).
- The manual is kept current in the same change as the feature, as the notes are (M9a): the session that lands a feature
  also updates its section of the manual and, by M4a, the page's bubble.
- This repository holds the manual's source; its HTML is planned for a separate repository published on github.io (M10,
  the user's own answer). The PDF, which the answer does not name, is built locally and kept out of git until the user
  says otherwise. The separate repository is the user's to create, and each upload of the HTML to it is a publication
  that gets the pre-publication sweep, as the pushes of this repository do.
- The first chapters written are the main page's: Chapter 5 with Chapters 19 and 21 (M11a).
- The screenshots are taken in the light theme, the pages' default (M12a).
- The book's title is "User's Manual for soundcardlab", with the program's name written as its pages and README write
  it (the user's choice); `metadata.yaml` holds it, so that every build carries it.
