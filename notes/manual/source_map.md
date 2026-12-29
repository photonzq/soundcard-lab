# Appendix E: where each section of the manual comes from

Each section of the manual is compiled from the design log (`../framework/framework_plan.md`, cited here as P and a
section number), the interface note (`../framework/interfaces.md`, cited as I and a section number) and the code. When
one of those changes, the rows below show which sections of the manual to read again (choice M9a). The manual's
equations, figures and tables carry labels, and the build numbers them; the tables below give, for each label, the
number that the same equation, figure or table has in the design log, or a dash where the manual derives it itself.

## Chapter 19, the spectrum

### Sections

| Manual section | Design log | Interface note | Code |
|---|---|---|---|
| `sec:spectrum-scaling`, the transform and its scaling to dBFS | P21, P63.3 | I11.2 | `engine/src/spectrum.cpp`, `engine/diagnostics/welch_reference_check.py`, `frontend/web/index.html` (defaults) |
| `sec:spectrum-coherent`, a tone on a bin centre | P21 (Eq. 22), P63.7 | — | the gateway's `snap_to_fft_bin`, the generator's phase accumulator |
| `sec:spectrum-noise-bin`, noise in one bin | P21, P63.3 (Eq. 248) | — | `engine/src/spectrum.cpp` |
| `sec:spectrum-windows`, windows | P63.1, P63.4 | — | `engine/src/spectrum.cpp` (the window table) |
| `sec:spectrum-window-table`, the windows offered | P63.4 (Table 123), P63.8, P84 | — | the engine's window table, the page's `FftDialog.ENBW_BINS` |
| `sec:spectrum-end-step`, ends that step | P63.1 | — | — |
| `sec:spectrum-averaging`, averaging | P52.1 | I11.2, I14.4, I14.5 | `engine/src/spectrum.cpp` |
| `sec:spectrum-overlap`, overlap and the equivalent count | P84.4, P101.2 | I11.2 | `engine/src/spectrum.cpp`, `engine/src/spectrum.h` |
| `sec:spectrum-vector`, the vector average of triggered frames | P52.3 | — | `engine/src/spectrum.cpp` |
| `sec:spectrum-density`, density units | P60.1 (Table 117) | — | `frontend/web/units.js` |
| `sec:spectrum-band-power`, band power | P51.3 | — | `frontend/web/app.js` |
| `sec:spectrum-clipped`, clipped frames left out | P51.2 | — | `engine/src/spectrum.cpp` |
| `sec:spectrum-linear`, the linear level axis | P96, P96.11, P96.12 | — | `frontend/web/units.js`, `frontend/web/app.js` |
| `sec:spectrum-spectrogram`, the spectrogram and the 3D waterfall | P80, P80.7, P156.6 to P156.8, P156.13, P162, P162.6 | — | `gateway/src/processing.cpp` (`sgram_segment_done`, `sgram_setup`), `frontend/web/waterfall.html` |
| `sec:spectrum-scope`, the scope's trace and its persistence | P81, P155 | I24 | the page's scope drawing, the engine's persistence |
| `sec:spectrum-zoom`, the zoom spectrum | P99 | I40.1 | the engine's zoom chain, the zoom window's page |
| `sec:spectrum-background`, a background subtracted | P172, P172.5, P172.6, P172.8 | — | `frontend/web/bgsub.js`, `frontend/web/app.js` (`bgFeedSpectrum`, `bgSpecKf`, `bgSgKf`) |

### Equations

| Manual label | Design log | Manual label | Design log |
|---|---|---|---|
| `eq:spec-dft` | — | `eq:spec-band-power` | Eq. 197 |
| `eq:spec-power` | — | `eq:spec-band-rms` | Eq. 198 |
| `eq:spec-level` | — | `eq:spec-clip-rise` | Eq. 195 |
| `eq:spec-bin-centre` | Eq. 22 | `eq:spec-clip-test` | Eq. 196 |
| `eq:spec-noise-bin` | Eq. 248 | `eq:spec-linear` | Eqs. 360, 361 (and 362) |
| `eq:spec-jitter` | Eq. 248 | `eq:spec-linear-pixel` | Eq. 363 |
| `eq:spec-cosine-sum` | — (P63.1) | `eq:spec-linear-rms` | Eq. 364 |
| `eq:spec-nenbw` | Eq. 249 | `eq:spec-linear-colour` | Eq. 365 (and 366, 367 in the text) |
| `eq:spec-window-response` | Eq. 250 | `eq:spec-sgram-combine` | — (P156.7) |
| `eq:spec-end-value` | Eq. 245 | `eq:spec-colour-step` | Eq. 558 |
| `eq:spec-far-leak` | Eq. 246 | `eq:spec-waterfall` | Eq. 295, with P80.7's steps |
| `eq:spec-end-step` | Eq. 247 | `eq:spec-scope-beat` | Eq. 547 |
| `eq:spec-avg-weights` | Eq. 209 | `eq:spec-scope-underread` | Eq. 548 |
| `eq:spec-exp-variance` | — (I14.5) | `eq:spec-scope-sinc` | Eq. 211 |
| `eq:spec-duration` | — (I14.4) | `eq:spec-persist-rate` | — (P81) |
| `eq:spec-overlap-rho` | Eq. 401 | `eq:spec-persist-brightness` | — (P81) |
| `eq:spec-meq` | Eq. 402 | `eq:spec-zoom-tap` | Eq. 370 |
| `eq:spec-meq-equal` | Eq. 403 | `eq:spec-zoom-span` | Eq. 371 |
| `eq:spec-meq-update` | Eq. 404 | `eq:spec-zoom-halfband` | Eq. 373 |
| `eq:spec-keff` | Eqs. 316, 317 | `eq:spec-zoom-delay` | Eq. 375 |
| `eq:spec-vector` | Eq. 215 | `eq:spec-zoom-band` | Eq. 376 |
| `eq:spec-vector-noise` | Eq. 216 | `eq:spec-zoom-transform` | Eq. 377 (and 378 in the text) |
| `eq:spec-vector-loss` | Eq. 213 | `eq:spec-bg` | Eq. 568 |
| `eq:spec-density` | Eq. 242 | `eq:spec-bg-scatter` | Eq. 569 |
| `eq:spec-band-density` | Eq. 243 | `eq:spec-bg-median` | — (P172.5) |
| `eq:spec-voltage-density` | Eq. 244 | `eq:spec-bg-codes` | — (P172.6) |

### Figures and tables

| Manual label | Design log | File |
|---|---|---|
| `fig:spec-hft144d` | Figure 214 (P84) | `../framework/figures/framework_hft144d_check.png` |
| `fig:spec-flicker` | Figure 161 (P63.1) | `../framework/figures/framework_floor_flicker_spectra.png` |
| `fig:spec-linear` | Figure 244 (P96) | `../framework/figures/framework_spec_linear_compare.png` |
| `fig:spec-waterfall` | Figure 203 (P80) | `../framework/figures/framework_waterfall_geometry.png` |
| `fig:spec-scope-sinc` | Figure 455 (P155) | `../framework/figures/framework_scopeint_short.png` |
| `fig:spec-bg` | Figure 496 (P172) | `../framework/figures/framework_bg_subtract.png` |
| `tbl:spec-windows` | Table 123 (P63.4), with P63.8's row for code 8 | — |
| `tbl:spec-overlap` | Table 191 (P84.4) | — |
| `tbl:spec-zoom` | — (from Eq. 371, P99) | — |
| `tbl:spec-bg` | Table 397 (P172), recomputed | — |

### Where the manual departs from the design log

- **The background's frame count** (`tbl:spec-bg`). Table 397 takes 1 s of background as 11 segments and a 1 s linear
  average as 11.0. The page's `bgFeedSpectrum` counts no time for the first frame and then the time since the frame
  before, so that 1 s of the default spectrum's frames, which come every 85.3 ms, takes 13 frames (119 for 10 s and 705
  for 60 s); a linear average over a duration holds the count of Eq. 14.4's rule (I14.4), 10 segments for 1 s and 116
  for 10 s. The manual's table is recomputed with those counts, which moves three entries by 0.1 to 0.3 dB. The table
  assumes a background measured on the latest FFT frame, whose frames are independent segments; the background's key
  (`bgSpecKey`) holds the FFT settings but not the averaging, so that it can be measured so and used under an average.
- **The 997 Hz tone at 44.1 kHz** (`sec:spectrum-coherent`). P21 gives $k_0 = 1481$ at 44.1 kHz and 65 536 points.
  The bin nearest 997 Hz is 1482, which `snap_to_fft_bin` would take; 1481 is the nearest odd bin. The manual says so
  and tells how to reach 1481.
- **The zoom table's lines** (`tbl:spec-zoom`). The table is for $N = 2048$, which shows 1601 lines.
- **The 7-term windows.** I11.2 names code 4 "Albrecht 2001"; P63.8 found that code 4 is not Albrecht's window, and
  code 8 is. The manual follows P63.8.

## Chapter 21, distortion and noise

### Sections

| Manual section | Design log | Interface note | Code |
|---|---|---|---|
| `sec:distortion-figures`, the figures of one tone | P21 (Eqs. 17 to 21) | — | — |
| `sec:distortion-measured`, what the Measurements panel computes | P21, P60, P63.4, P167.2 | I18 | `gateway/src/measure.cpp` (`band_limits`, `lobe_power`, `meas_spectrum`, `meas_crosstalk`), `frontend/scm_client/measure.py`, `frontend/web/index.html` (the panel's bubble) |
| `sec:distortion-thd-floor`, why THD reads lower than THD+N | P21 (Eq. 24), P28.2 (Eq. 74) | — | — |
| `sec:distortion-analysis-floor`, the floor the analysis sets | P21 (Eq. 23, Table 32, Figure 20) | — | `notes/framework/scripts_archive/distortion_floor.py`, `manual_chapters/ch21_floor_hft144d.py` |
| `sec:distortion-imd`, intermodulation and multitone signals | P21 (Table 33, Figure 24), P123 (Tables 307 to 309, Eqs. 487 and 488, Figure 377) | I18 | `gateway/src/measure.cpp` (`meas_intermod`, `meas_dim`, `meas_multitone_tdn`), `frontend/web/plot.js` (`MT_SIGNALS`) |
| `sec:distortion-coherent`, coherent readings of the harmonics | P35 (Eq. 113), P82 (Eqs. 307, 309, 311, 313 and 314, Table 188, Figure 213) | I26.1, I26.2, I26.6 | `engine/src/harmonics.h` (`harmonics_measure`) |
| `sec:distortion-sweeps`, distortion against level and frequency | P28.2 (Eqs. 72 and 73), P33 (Eqs. 100 to 105, Figure 75), P33.2 (Eqs. 102 and 103), P35, P90.3 (Eqs. 338 and 339) | I26.3, I26.4 | `gateway/src/sweep_calc.cpp`, `frontend/web/sweeps.html` |
| `sec:distortion-jtest`, the J-test | P48.3 (Eqs. 186 to 188, Table 99), P87 (Eqs. 323 to 326, Tables 204 to 206) | I18.1 | `gateway/src/measure.cpp` (`meas_jtest`), `notes/framework/jtest_protocol.md` (its Eqs. 6 and 7, Figure 2) |

### Equations

| Manual label | Design log | Manual label | Design log |
|---|---|---|---|
| `eq:dist-model` | Eq. 17 | `eq:dist-played` | Eq. 487 |
| `eq:dist-thd` | Eq. 18 | `eq:dist-crest` | Eq. 488 |
| `eq:dist-thdn` | Eq. 19 | `eq:dist-fit` | Eq. 313 |
| `eq:dist-snr-ideal` | Eq. 20 | `eq:dist-fit-var` | Eq. 314 |
| `eq:dist-enob` | Eq. 21 | `eq:dist-coherent-floor` | Eq. 113 |
| `eq:dist-lobe` | — (I18) | `eq:dist-power-bias` | Eq. 309 |
| `eq:dist-band` | — (I18, `band_limits`) | `eq:dist-wander` | Eq. 311 |
| `eq:dist-noise` | — (I18) | `eq:dist-compression` | Eq. 100 |
| `eq:dist-enob-fs` | — (`meas_spectrum`) | `eq:dist-cubic-thd` | Eq. 72 |
| `eq:dist-a-weight` | — (`meas_spectrum`; P167.2) | `eq:dist-thdn-model` | Eq. 73 |
| `eq:dist-noise-a` | — (`meas_spectrum`) | `eq:dist-p1db` | Eq. 101 |
| `eq:dist-dr` | — (`meas_spectrum`; P21) | `eq:dist-ccif-d3` | Eq. 102 |
| `eq:dist-crosstalk` | — (`meas_crosstalk`) | `eq:dist-ip3` | Eq. 103 |
| `eq:dist-thd-floor` | Eq. 74 (and Eq. 24) | `eq:dist-dr-model` | Eq. 104 |
| `eq:dist-clock-offset` | Eq. 23 | `eq:dist-power-axis` | Eq. 105 |
| `eq:dist-imd-mod` | — (I18, `meas_intermod`) | `eq:dist-dwell` | Eqs. 338 and 339 |
| `eq:dist-imd-dfd` | — (I18, `meas_intermod`) | `eq:dist-jtest-samples` | Eq. 186 |
| `eq:dist-imd-power` | — (I18, `meas_intermod`) | `eq:dist-jtest-lines` | Eq. 187 |
| `eq:dist-dim` | — (`meas_dim`) | `eq:dist-jitter-sideband` | Eq. 188 |
| `eq:dist-tdn` | — (`meas_multitone_tdn`) | `eq:dist-jtest-floor` | Eq. 323 |
| `eq:dist-jtest-bounds` | Eq. 326 (with Eq. 325) | `eq:dist-jitter-floor` | Eq. 324 |
| `eq:dist-jtest-scatter` | — (`jtest_protocol.md`, its Eq. 6) | `eq:dist-shared-clock` | — (`jtest_protocol.md`, its Eq. 7) |

### Figures and tables

| Manual label | Design log | File |
|---|---|---|
| `fig:dist-floor` | Figure 20 (P21) | `../framework/figures/framework_leakage_floor.png` |
| `fig:dist-imd` | Figure 24 (P21) | `../framework/figures/framework_imd_methods.png` |
| `fig:dist-signals` | Figure 377 (P123) | `../framework/figures/framework_multitone_presets_tones.png` |
| `fig:dist-fit` | Figure 213 (P82) | `../framework/figures/framework_fit_vs_fft.png` |
| `fig:dist-levels` | Figure 75 (P33) | `../framework/figures/framework_levels_curves.png` |
| `fig:dist-jtest-marks` | Figure 2 of `jtest_protocol.md` | `../framework/figures/framework_jtest_marks_16.png` |
| `tbl:dist-floor` | Table 32 (P21), with a row for HFT144D added | — |
| `tbl:dist-imd` | Table 33 (P21), as built (I18) | — |
| `tbl:dist-signals` | Table 307 (P123) | — |
| `tbl:dist-fit` | Table 188 (P82), without its row for a two-bin estimate | — |
| `tbl:dist-jtest-lines` | Tables 99 (P48.3) and 204 (P87) | — |
| `tbl:dist-jtest-floor` | Table 205 (P87) | — |

### Where the manual departs from the design log

- **The bits that the J-test's step changes** (`sec:distortion-jtest`). P48.3 says that the 22 low bits of every word
  change together. C00000 and BFFFFF, like 400000 and 3FFFFF, differ by 7FFFFF, so that 23 bits change (15 in the
  16-bit form); the manual says 23.
- **HFT144D's floor** (`tbl:dist-floor`). Table 32 has no row for HFT144D, the default since P63.4. The manual adds one
  computed with the same estimator by `manual_chapters/ch21_floor_hft144d.py` (−143.6 dB at 100 ppm, −136.2 dB at half
  a bin), which first reproduces Table 32's rows for the rectangular and the 7-term windows within 0.03 dB.
- **The default band and the signals near 20 kHz** (`sec:distortion-imd`). No note states it. With Band to at 20 kHz,
  `lobe_power` refuses a lobe that crosses the band's top, so that `meas_intermod` returns nothing for the CCIF pair at
  19 and 20 kHz and for AES17's difference-frequency pair, and `meas_multitone_tdn` finds two of the three-tone
  signals' tones, fewer than its minimum of three. This was found by reading `gateway/src/measure.cpp`, not by a run.
  The manual tells the user to raise Band to; a change in the program (for example, a band that follows the signal)
  would be the user's decision.
- **Definitions found only in the code.** I18 does not define DIM, multitone TD+N or crosstalk, although P21's Table
  29 points to it; the manual's definitions come from `gateway/src/measure.cpp`.
- **Design text that the program has left behind.** P21's statement that the spectrum uses the 7-term window (the
  default is HFT144D since P63.4); P28.2's level sweep, `levelsweep.py`, and Table 29's row "Distortion against level"
  (the Sweeps page replaced them, I26.4); and P35's proposed demodulator, which was built as the fit of Eq. 313. The
  manual describes the program as built.
- **Citations that differ between the log and the code.** For ENOB, P21 cites MT-003 Eq. 1, p. 5 and IEEE 1241 §9.4;
  the code cites MT-003 Eq. 2, p. 6 and IEEE 1241 §9.4.2, Eq. 71, p. 67 for the form referred to full scale. The manual
  cites Eq. 1 for the general form and the code's citations for the full-scale form.
- **Not yet linked.** The frequency-response page's synchronised sweep and the lock-in are named but not referred to by
  label; the references follow when their chapters are written.

## Chapter 5, the main page

### Sections

| Manual section | Design log | Interface note | Code and bubbles |
|---|---|---|---|
| `sec:main-page`, the page and where its settings live | P63.7, P86.14 | I8 | `frontend/web/index.html`, `app.js` (`showState`, `VIEW_IDS`, `sendView`, `followView`), `header.js`, `gateway/src/main_page.cpp`, `gateway/src/processing.cpp` (`scope_init`, `spectrogram_init`), `gateway/src/measure.h` |
| `sec:main-page-plots`, the plots and what they share | P170.6, P170.7 | I9.8, I9.15 | `plot.js` (`zoomButtons`), `app.js` (`setOpen`, `writeReadout`, `staleReason`), `capture.js` |
| `sec:main-page-display`, the Display panel | P68 | — | `plot.js` (`channelTicks`, `freqAxisOf`, `fitFreqLists`), `units.js` (`SYSTEMS`), `save.js`; bubbles `#f-range-about`, `#units-about` |
| `sec:main-page-scope`, the scope | P52.1 to P52.4, P81, P155.10, P155.11 | I9.13, I11.1, I11.4, I24 | `app.js` (`triggerFields`, `scopeLevelMarks`, `showScopeAverage`, `persistCount`, `scopeCursor`); bubbles `#sdraw-help`, `#savg-help`, `#persist-help` |
| `sec:main-page-spectrum`, the spectrum | P51.2, P51.3, P52.3, P60, P63.7, P84.4, P85, P96, P101.2, P101.4, P132.4, P172 | I8.7, I9.16, I11.2, I11.3, I14 | `app.js` (`updateSpecInfo`, `showReadout`, `vectorOptions`, `crossFields`, `showBandPower`, `bgUi`, `bgBottom`, `specCsvLink`), `fftdialog.js`, `bgsub.js`; bubbles `#spec-scale-help`, `#fft-about`, `#avg-help`, `#avg-reject-help`, `#cross-help`, `#band-help`, `#rta-help`, `#bg-about` |
| `sec:main-page-spectrogram`, the spectrogram | P51.4, P96.6, P156.7 to P156.10, P162.3, P162.6, P172.8 | I8.7, I9.14, I9.16 | `app.js` (`drawSpectrogram`, `sgReset`, `drawSlices`, `sgCursor`, `wfBg`), `settings.js`, `display.js`; bubbles `#sg-cmap-about`, `#sg-laxis-help`, `#sg-slices-help` |
| `sec:main-page-measurements`, the measurements | P21, P51.5, P68, P87, P96.11, P96.12 | I18, I18.1 | `app.js` (`showMeasurements`, `intermodRows`, `jtestRows`, `jtestMessage`, `setForJtest`, `drawJtestMarks`), `gateway/src/measure.cpp`; bubbles `#m-wave-help`, `#m-spec-help`, `#m-jtest-help` |
| `sec:main-page-sources`, the tone generator and the signal sources | P123, P124 | I8.1, I8.6, I8.8, I9.11 | `app.js` (`sendTone`, `setOutputs`, `kindFields`, `pulseFields`, `startSource`, `sourceText`), `plot.js` (`sourceLevelLabel`, `mtTones`), `index.html` (the sources' `data-kind`); bubbles `#knob-about`, `#src-level-help` |
| `sec:main-page-io`, the Engine, Events, Input and Output panels | P78 | I8.12 | `app.js` (`streamText`, `showProcessing`, `showInputLevels`, `showInputClips`, `volumeText`), `index.html` (the dialog "Gain and microphone"); bubbles `#engine-about`, `#filt-about`, `#zero-runs-about`, `#out-volume-about`, `#ic-kinds` |
| `sec:main-page-procedures`, measurements step by step | P21, P52, P60, P81.4, P85.6, P101.4, P123.5, P156.7, P172.1 | I14.1, I18, I18.1 | — |
| `sec:main-page-pitfalls`, what spoils a measurement | P51.2, P52.2 (Eq. 214), P63.1, P101.4 (Eq. 406), P155.2, P155.9, P156.7, P162.3, P172.1, P172.5 | I14.1, I18 | — |

`tbl:main-page-rows` has no counterpart in the design log; it gathers I18 and the bubble `#m-spec-help`.

### Where the manual departs from the notes

- **The page's README is behind the page.** `frontend/README.md` gives the time span up to 1 s (the page offers 10 s),
  fewer FFT lengths, windows and overlaps, spectrogram lengths of 256 to 16 384 points (the page offers 16 to
  1 048 576), a DC row, an rms row and harmonics 2 to 5 in the measurements (the page has neither row and counts nine
  harmonics), device lists in the Input and Output panels (now in the Settings dialog), "Hold" (now "Hold plots"), and
  the 7-term window alone for noise (I18 adds HFT144D). The manual follows the page.
- **The 3D window and the background.** The bubble `#bg-about` and the README say that the 3D window keeps the raw
  levels. The code (`wfBg`), P172.8 and I9.16 subtract its rows while the spectrogram's subtraction is on; the manual
  follows the code, and the bubble and the README need the same change.
- **Smaller differences in the notes.** I8.7's quoted spectrogram heading differs from the text that the code writes;
  I8.3 lists ten page links where the page has eleven, with Correlation; P60.2 calls the spectrum's Units the page's
  own, while P86.14 keeps it in the gateway too; P51.1's correlation forms in the cross box moved to the Correlation
  page (P145.9); P155.1's Draw list was replaced by that of P155.10 and P155.11; and P172.3's proposed switch
  "Background" was built as "Bkg".
- **Not stated by any source, and so left out.** The Auto trigger mode's time-out, and why the spectrogram's window
  list leaves out the 7-term Blackman–Harris window.
- **Labels whose meaning is in doubt.** The source field "Starting phase (degrees)" is named without explaining it,
  since I8.6 defines a wave's phase at the output stream's frame 0. The source line "By the engine" is described as
  naming whose results the figures are read from, since the gateway computes the figures (I18, P104.4).
- **The screenshots are taken live, not drawn** (choices M6c and M12a). `manual_chapters/ch05_screenshots.py` runs an
  engine and a gateway of their own instance of the program on the computer's own microphone and speaker, plays tone 1
  at −30 dBFS into the room for the few seconds the pictures need, and takes all nine in a headless Edge in the light
  theme; it retakes them after the page changes. The levels in them are that room's and that computer's, so the
  captions state only what a retake keeps: the settings, the tone and what each panel shows.

### Figures

| Manual label | Design log | File |
|---|---|---|
| `fig:main-page` | — (taken live) | `figures/ch05_page.png` |
| `fig:main-export-spectrum` | — (exported by the page, P170) | `figures/ch05_export_spectrum.png` |
| `fig:main-export-scope` | — (exported by the page, P170) | `figures/ch05_export_scope.png` |
| `fig:main-export-spectrogram` | — (exported by the page, P170) | `figures/ch05_export_spectrogram.png` |
| `fig:main-scope` | — (taken live) | `figures/ch05_scope.png` |
| `fig:main-spectrum` | — (taken live) | `figures/ch05_spectrum.png` |
| `fig:main-spectrogram` | — (taken live) | `figures/ch05_spectrogram.png` |
| `fig:main-measurements` | — (taken live) | `figures/ch05_measurements.png` |
| `fig:main-tone` | — (taken live) | `figures/ch05_tone.png` |
