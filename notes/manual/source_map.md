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
- **Not yet linked.** The frequency-response page's synchronised sweep is named but not referred to by label; the
  reference follows when its chapter is written. The lock-in's line refers to `sec:lockin-page-procedures`.

## Chapter 5, the main page

### Sections

| Manual section | Design log | Interface note | Code and bubbles |
|---|---|---|---|
| `sec:main-page`, the page and where its settings live | P63.7, P86.14, P174 (typing numbers) | I8 | `frontend/web/index.html`, `app.js` (`showState`, `VIEW_IDS`, `sendView`, `followView`), `header.js`, `gateway/src/main_page.cpp`, `gateway/src/processing.cpp` (`scope_init`, `spectrogram_init`), `gateway/src/measure.h` |
| `sec:main-page-plots`, the plots and what they share | P170.6, P170.7, P170.12 | I9.8, I9.15 | `plot.js` (`zoomButtons`), `app.js` (`setOpen`, `writeReadout`, `staleReason`), `capture.js` |
| `sec:main-page-display`, the Display panel | P68 | — | `plot.js` (`channelTicks`, `freqAxisOf`, `fitFreqLists`), `units.js` (`SYSTEMS`), `save.js`; bubbles `#f-range-about`, `#units-about` |
| `sec:main-page-scope`, the scope | P52.1 to P52.4, P81, P155.10, P155.11 | I9.13, I11.1, I11.4, I24 | `app.js` (`triggerFields`, `scopeLevelMarks`, `showScopeAverage`, `persistCount`, `scopeCursor`); bubbles `#sdraw-help`, `#savg-help`, `#persist-help` |
| `sec:main-page-spectrum`, the spectrum | P51.2, P51.3, P52.3, P60, P63.7, P84.4, P85, P96, P101.2, P101.4, P132.4, P172 | I8.7, I9.16, I11.2, I11.3, I14 | `app.js` (`updateSpecInfo`, `showReadout`, `vectorOptions`, `crossFields`, `showBandPower`, `bgUi`, `bgBottom`, `specCsvLink`), `fftdialog.js`, `bgsub.js`; bubbles `#spec-scale-help`, `#fft-about`, `#avg-help`, `#avg-reject-help`, `#cross-help`, `#band-help`, `#rta-help`, `#bg-about` |
| `sec:main-page-spectrogram`, the spectrogram | P51.4, P96.6, P156.7 to P156.10, P162.3, P162.6, P172.8 | I8.7, I9.14, I9.16 | `app.js` (`drawSpectrogram`, `sgReset`, `drawSlices`, `sgCursor`, `wfBg`), `settings.js`, `display.js`; bubbles `#sg-cmap-about`, `#sg-laxis-help`, `#sg-slices-help` |
| `sec:main-page-measurements`, the measurements | P21, P51.5, P68, P87, P96.11, P96.12 | I18, I18.1 | `app.js` (`showMeasurements`, `intermodRows`, `jtestRows`, `jtestMessage`, `setForJtest`, `drawJtestMarks`), `gateway/src/measure.cpp`; bubbles `#m-wave-help`, `#m-spec-help`, `#m-jtest-help` |
| `sec:main-page-sources`, the tone generator and the signal sources | P123, P124 | I8.1, I8.6, I8.8, I9.11 | `app.js` (`sendTone`, `setOutputs`, `kindFields`, `pulseFields`, `startSource`, `sourceText`), `plot.js` (`sourceLevelLabel`, `mtTones`), `index.html` (the sources' `data-kind`); bubbles `#knob-about`, `#src-level-help` |
| `sec:main-page-io`, the Engine, Events, Input and Output panels | P78 | I8.12 | `app.js` (`streamText`, `showProcessing`, `showInputLevels`, `showInputClips`, `volumeText`), `index.html` (the dialog "Gain and microphone"); bubbles `#engine-about`, `#filt-about`, `#zero-runs-about`, `#out-volume-about`, `#ic-kinds` |
| `sec:main-page-procedures`, measurements step by step | P21, P52, P60, P81.4, P85.6, P101.4, P123.5, P156.7, P172.1 | I14.1, I18, I18.1 | — |
| `sec:main-page-rest`, the main page from a program, over the REST routes | P50.3, P50.9, P50.12, P50.13, P174 | I8, I9.17, I11, I14, I18, I24.5, I39 | `gateway/src/remote.cpp` (the routes), `server.cpp` (the program's page, its views and the names it keeps), `gw_core.cpp` (`views`), `main_page.cpp` (`scope_message`, `spectrum_message`, `spectrogram_message`, `measure_message`, `persist_message`, `readout_of`), `generator.cpp` (`gen_tone_message`, `gen_source_message`, `gen_outputs_mask`), `measure.cpp`, `files.cpp` (the CSV routes); `frontend/examples/rest_example.py`, `rest_persist_example.py` |
| `sec:main-page-pitfalls`, what spoils a measurement | P51.2, P52.2 (Eq. 214), P63.1, P101.4 (Eq. 406), P155.2, P155.9, P156.7, P162.3, P172.1, P172.5 | I14.1, I18 | — |

`tbl:main-page-rows` has no counterpart in the design log; it gathers I18 and the bubble `#m-spec-help`.
`tbl:rest-routes` and `tbl:main-page-rest` have none either; they gather I39 and I8's rows with the code named in the
row of `sec:main-page-rest`.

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
- **A source with no output ticked.** The chapter gave as the reason for "Tick at least one output." that the engine
  would take no outputs as every one, as the comment in `app.js` (`startSource`) says. The gateway's
  `gen_outputs_mask` and the engine (`engine_main.cpp`, the source's channel mask) take a mask of 0 as no output; the
  chapter now says that the source would play on no output, and the comment is stale. I8's `source` row agrees with
  the code.
- **The REST section against the code** (`sec:main-page-rest`, read against the code named in its row). The section
  follows the code where the notes differ:
  - The state's `spectrum` record carries `complete` only while the gateway computes the spectrum itself
    (`main_page.cpp`, the state's spectrum fields); with the engine's results it is absent, so that I39.3's example
    path `spectrum.complete` answers 404. The section reads `complete`, `segments` and `target` from the readout.
  - I8's `readout` row describes `peaks` as the largest tone above 10 Hz; the code reports each channel's fundamental
    inside the measurement band.
  - I8's `views` row says that a view left out of the message stays off; a view other than the four that a page has
    by default is switched off by its absence even when it was on (`gw_core.cpp`, `views`).
  - I8's rows leave out fields that the page sends and the gateway takes: the spectrum's `reject_overload` and
    `vector`, the measurement's `jtest` and `jtest_margin_db`, the tone's `continuous`, the views `persist` and
    `xy_persist`; the messages `persist`, `scope_average`, `xy_persist` and `spectrum_view` have no row of their own
    (I24.5, I31.2, I33.5 and I36.1 describe them). The readout's `multitone`, `dim` and `crosstalk` are described
    nowhere in the interface note.
  - The scope's trigger arrives as `trigger` and is kept in the state as `scope.type`, which I8's `state` row does not
    say.
  - Sources 7 and 8 (slots 6 and 7) are always the inputs' pass-through (`generator.cpp`, I25.4), while the main page
    offers eight sources of every kind; I8's `source` row does not say so.
  - I39.7 says that the checks refuse a body over 64 KiB; the routes refuse one over 1 MiB, as I39.2 says, and
    `remote_check.cpp` checks that.
  - An independent read of the section against the code corrected the draft: the answer's `done` (true when no run
    is going), the `204` and `404` of a trace request (`404` only with `after` 0), the readout's `complete` (only for a
    linear average of a count or a length), the decoding listing's axis for minimum-maximum pairs, the program's wait
    for the tone to reach the input before the average restarts, its deadline and its handling of a `404`, the views
    of the other pages, the gateway's reading of the results from a program's first request, the `run` message's
    `running`, the header's note (not for `views` and `display`), and the CSV route's `?axis=linear`.
- **Fixed: a tone message whose frequency is not a number.** `gen_tone_message` (`generator.cpp`) kept a `freq_hz`
  that was not a number as the requested frequency, NaN, answered "frequency or level is not a number" and returned
  before it sent anything; every later `tone` message without a valid `freq_hz`, `{"type": "tone", "on": false}`
  included, then got the same answer and did nothing, so that the tone could not be stopped by that message until a
  valid frequency came. A program that sent `"1.5k"` reached this, and so did a page's empty frequency field, which
  arrives as `null`; tones 2 to 4 did the same. As the user asked, both handlers now refuse the whole message before
  they take anything (P174.4; I8's `tone` row), and the generator check's reference holds the cases, so that the
  section's quoted answer is now the whole effect.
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

## Chapter 8, the Lock-in page

### Sections

| Manual section | Design log | Interface note | Code and bubbles |
|---|---|---|---|
| `sec:lockin-page`, the page and where its settings live | P22, P86.3, P86.10 (Table 201), P174 (typing numbers) | I8 (the `lockin` and `delta` rows), I8.3, I9.2, I9.5, I9.8, I16.2, I16.5 | `frontend/web/lockin.html`, `lockin.css`, `lockin.js` (`sendViews`, `readSubRow`, `narrowReadout`), `splitter.js`, `gateway/src/state_defaults.inc`, `gateway/src/preset.cpp` (`sec_lockin`, `load_lockin`) |
| `sec:lockin-page-demod`, setting a demodulator | P22, P145.17, P99.20 | I16.1, I16.4, I40.3, I40.5 | `lockin.js` (`markOn`, `loadDemod`, `buildChans`, `fields`, `sendDemod`, `badFields`, `showReplies`, `reply`), the engine's refusals (`lockin_demod_problem` in `engine/src/lockin.cpp`) |
| `sec:lockin-page-table`, the readout table | P22, P92.3 | I9.4, I16.1, I16.3, I16.5 | `lockin.js` (the readout rows, `readSubRow`), `lockin.html` (the table's columns), `lockin.css` |
| `sec:lockin-page-rate`, the output rate | P22 (Eq. 30), P26 (Eqs. 55 and 56) | I16.1, I16.7 | `lockin.js` (`showPending`), `gateway/src/lockin.cpp` (`lockin_message`), `engine/src/lockin.cpp` (`min_rate`, `choose_D`); bubble `#li-rate-about` |
| `sec:lockin-page-phase`, the offset, Auto phase and the knob | P24.1, P24.3, P24.5, P24.6, P58, P59 | I8 (the `delta` row), I9.11, I16.4, I16.6, I16.8, I16.9, I23.2, I26.6, I41 | `gateway/src/delta.cpp` (`measure_steps`, `delta_state`), `gateway/src/delta_est.cpp` (`delta_loop_estimate`), `lockin.js` (`showDelta`), `knob.js`; the title of `#li-auto` and the offset's bubble |
| `sec:lockin-page-plots`, strip chart, X-Y plot and phasors | P92.5 | I9.2, I9.8, I9.9, I16.2, I16.5 | `lockin.js` (`drawStrip`, `drawPolar`, `demodUnits`), `plot.js` |
| `sec:lockin-page-stats`, the statistics | P82.3, P103 | I8.4, I16.3 | `lockin.js` (`showStats`), `engine/src/lockin.cpp` (`lockin_stats`); bubble `#li-stats-help` |
| `sec:lockin-page-units`, Units | — | — | `units.js` (`SYSTEMS`, `CalUnits.onChange`), `lockin.js` (`demodUnits`); bubble `#li-units-about` |
| `sec:lockin-page-history`, saving the history | P54.1, P54.3, P54.4, P54.6, P54.7, P56.1, P92.5 | I8.2, I37, I37.3 | `gateway/src/files.cpp` (`files_trace_route`, `trace_lockin`, `trace_lockin_stream`, `lockin_disk_csv`, `files_lockin_history_state`), `gateway/src/lockin_disk.cpp` and `.h`, `gateway/src/calexport.cpp`, `lockin.js` (`showHistory`) |
| `sec:lockin-page-feedback`, the fast demodulators and the controller | P24, P24.1, P24.2 | I8.5, I16.6, I16.7 | `engine/src/feedback.cpp` (`fast_feed`, `ctl_render`), `lockin.js` (`fbFields`, `showFeedbackState`) |
| `sec:lockin-page-pll`, the PLL | P22, P78.5, P92.2, P92.5 | I16.2, I16.3, I16.4 | `engine/src/pll.cpp`, `lockin.js` (the PLL lines); the PLL panel's bubble |
| `sec:lockin-page-rest`, the Lock-in page from a program | P50.9, P174 | I8 (the `lockin` and `delta` rows), I8.2, I16, I22.6, I39 | `gateway/src/lockin.cpp` (`lockin_message`, the snapshot, `say`), `delta.cpp`, `files.cpp` (`trace_lockin_stream`, the history's CSV) |
| `sec:lockin-page-procedures`, measurements step by step | P22, P24.3, P44.7, P82.6, P86.2 | I16.1, I16.7 | `notes/framework/gain_stability.md` (its Section 1) |
| `sec:lockin-page-pitfalls`, what spoils a lock-in measurement | P22, P24.3, P24.4, P82.6 (Table 186) | I8.11, I13.1, I16.2, I17 | `notes/framework/e2x2_frame_drops.md` (its Section 9.5 and Eq. 23) |

`tbl:lockin-page-rest` and `tbl:lockin-page-rest-frames` have no counterpart in the design log; they gather I8's
`lockin` and `delta` rows and I16 with the code named in the row of `sec:lockin-page-rest`.

### Where the manual departs from the notes

- **The REST section against the code** (`sec:lockin-page-rest`). The section follows the code where the notes
  differ:
  - I8's `lockin` row lists the snapshot's `demods`, `plls`, `stream` and `rate`; the code always adds each
    demodulator's `cal` and the top-level `calibration` (I22.6), and with the feedback `fast` and `ctl` (I16.6),
    whose list of `ctl`'s fields leaves out `outside`.
  - I8's row writes the PLL's fields beside `pll_set`; the gateway reads them inside `settings`, as the page sends them.
  - I16.7 says that a client computes the means' delay from D, command 50's fourth result; the gateway passes D on
    nowhere, so that a program derives it from the input's rate and the output rate.
  - I16.4's restart of every demodulator (code 53 with −1) and its restart of chosen demodulators' statistics (code 65's
    second argument) cannot be reached from a message: the gateway takes an `index` from 0 to 7 and sends no second
    argument.
  - A `means` other than 1 is taken as 2, not refused, while I8 says 1 or 2.
  - I8 gives the history's frames on disk as $\mathrm{round}(T f) + 1$; the code (`files.cpp`) keeps
    $\mathrm{round}(T f)$.
  - The gateway takes an unknown name without a refusal (in `set` an `input` as `single` and a `ref` as the
    oscillator, in `fast_set` a `ref` as the generator, in `ctl_set` a `quantity` as `r` and an `actuator` as
    `amplitude`), and an `index` out of range or an unknown `action` sends nothing and leaves no reply; the section says
    so, and whether such messages should be refused is the user's to decide.
  - An independent read of the section against the code corrected the draft: Auto phase sets the offset at once when
    enough settled outputs are in hand, and its waiting reply comes in the answer; the fall-backs differ by action;
    the frames carry ratios for a demodulator with Ratio to and NaN after a change of the output rate; `settled` waits
    again after a Restart, a retune or a change of the means; the controller's `demod` is a fast demodulator; and the
    program plays tone 1, checks for a refusal and has a deadline.
- **Auto phase's waiting line** (`sec:lockin-page-phase`), fixed. The page's `reply` in `lockin.js` showed only texts
  that hold "refused: ", so that the line that the Auto phase button's title, I16.5 and P58 promise ("… Auto phase
  averaging the newest 10 time constants, N s left") never appeared. The user chose option A of P58.1: the page now
  shows Auto phase's waiting and cancelled lines in the caution colour (P58.2, tried live in P58.3), and the manual
  describes that. P58.1 also took Auto phase for a demodulator that is off to set its stored offset to 0; a live run
  showed that the engine refuses it before its state is read (P58.3), so that it never did. The engine's refusal of
  Auto phase, Off and Restart for a demodulator that is off now reads "demodulator is off" instead of "no such
  demodulator" (P58.4), as the manual says.
- **The statistics during settling** (`sec:lockin-page-stats`), fixed. The bubble `#li-stats-help` said that the
  outputs taken while the filter settles count, while the engine admits only settled outputs (`engine/src/lockin.cpp`,
  the statistics' push; I16.3, I8.4) and the page shows "-" while a demodulator settles (`showStats`). The bubble now
  says what the engine does (P103.5), as the manual does.
- **Ref. (Hz) for a PLL reference** (`sec:lockin-page-table`). P92.3 and its Table 214 say that the column follows the
  PLL live. The engine sets it at Set demodulator and at a retune only, as the column's bubble says ("for a PLL, as at
  Set demodulator"); the manual follows the engine.
- **The loop line's 4 ms.** The loop line's bubble calls them the gateway's polls. They are the engine's capture-thread
  poll and its processing loop's sleep, 2 ms each (P24.1; `gateway/src/delta_est.h`). Chapter 22 calls them polls
  without naming whose, and says that the line leaves out the filter's delay.
- **The history's length** (`sec:lockin-page-history`). I8.2's first bullet and `state_defaults.inc` give `history_s`
  as 600 s at the start, which describes the memory-only gateway that the checks use; the gateway program reports the
  disk history's length, 36 000 s (10 h) at the start (`files.cpp`, `files_lockin_history_state`; the check of P54.6).
  The README's "Current results as CSV" still describes a history of the newest X and Y of the demodulators that are
  on, 600 s at the start. The manual follows the program.
- **"room for N frames".** I8's `lockin` row gives the disk history's frames as round(history_s × rate) + 1, while
  `files.cpp` computes them without the + 1. The manual quotes the line's words and no count.
- **The history's length and presets.** P86.2 (Table 193) lists `history_s` among the messages that loading a preset
  sends; P86.10 (Table 201) and `preset.cpp` leave it out. The manual follows `preset.cpp`.
- **The history's blocks on disk.** P54.1 and P54.2 describe 16 channels in blocks marked "LKH1"; the program writes
  "LKH2" blocks that also carry the PLLs (P92.5, `lockin_disk.h`). The sizes per demodulator that the manual gives did
  not change.
- **Fields that the choice does not use.** I9.1 item 2 says that such a field is hidden, not disabled; the Lock-in page
  disables them (`fields`, `fbFields`), as I16.5 states. The manual follows the page.
- **The X-Y plot's time.** A comment in `lockin.js` says that the X-Y plot shows X against Y over the strip chart's
  span; `drawPolar` uses the X-Y persistence, as I16.5 says. The manual follows `drawPolar`.
- **Who uses the offset.** The offset's bubble names the lock-in and the scope's generator trigger. The fast
  demodulators (I16.6), the Generator page's pass-through latency (I23.2), the Meters page's harmonic fit, the sweeper's
  harmonic demodulator (I26.6, P89.7) and the Correlation page (I41) use it too; the manual names the first of them and
  "the other pages that demodulate a generator tone".
- **Design text that the program has left behind.** The opening of I16 and P22 say that the commands and the page are
  still to be built; P22 says that the engine raises the rate to the bound of Eq. 30, where it also rounds the rate
  up to a divisor of the sample rate; P24.5's Table 44 says that no burst is chosen yet, where `delta.cpp` fixes white
  noise at −20 dBFS for 0.5 s, a search of ±0.25 s widened to ±1 s and a peak at least twice the next; and P22's
  Table 38 and P24's Table 43 list cases where the page has the defaults that the manual gives. The manual describes
  the program as built.
- **Not confirmed, and so left out.** What the State column shows while a demodulator's generator tone does not play
  (P86.2 says "no reference" until the tone plays; the engine's Set reply reads "demodulator set; its tone does not
  play"), and the largest harmonic, 255, that the command's 8-bit field carries, which the page does not enforce
  (I16.4).
- **Measurements quoted.** The rate difference of two devices (`sec:lockin-page-procedures`) is P44.7's set-up, which
  has not been tried on two devices, and the manual says so. The gain stability of a loopback comes from
  `notes/framework/gain_stability.md`, a record of one interface at 192 kHz; its numbers are that record's.
- **The pictures' bars** (`sec:lockin-page-plots`). The main page's plots give their pictures the lines "Settings:" and
  "Shown:" (`captureInfo`, P170.7), and P170.7 records that the other pages give none yet. The Lock-in page's strip
  chart exports the title line alone, the page, the panel and the moment, with the moment and the input device in the
  PNG's text (P170.9); the manual says that its bar has no such lines.
- **The screenshots are taken live, not drawn** (choices M6c and M12a). `manual_chapters/ch08_screenshots.py` runs an
  engine and a gateway of their own instance of the program, plays tone 1 at 1 kHz and −30 dBFS through the computer's
  own speaker, measures the offset with Measure (a burst of 0.5 s at −20 dBFS), sets three demodulators and Auto
  phase, and takes the six pictures in a headless Edge in the light theme, with about 30 s of sound in all. The levels,
  the offset and the phases in them are that room's and that computer's; the captions give the settings, and the
  run's readings only as examples.

### Figures

| Manual label | Design log | File |
|---|---|---|
| `fig:lockin-page` | — (taken live) | `figures/ch08_page.png` |
| `fig:lockin-demod-panel` | — (taken live) | `figures/ch08_demod_panel.png` |
| `fig:lockin-demods` | — (taken live) | `figures/ch08_demods.png` |
| `fig:lockin-offset` | — (taken live) | `figures/ch08_offset.png` |
| `fig:lockin-strip` | — (taken live) | `figures/ch08_strip.png` |
| `fig:lockin-export-strip` | — (exported by the page, P170) | `figures/ch08_export_strip.png` |

## Chapter 22, the lock-in

### Sections

| Manual section | Design log | Interface note | Code |
|---|---|---|---|
| `sec:lockin-demod`, demodulation and the references | P18 (Eqs. 14 and 15), P22 (Eq. 25, Table 36, Figure 29), P99.2 (Eq. 370) | I16.1, I16.6, I16.8 | `engine/src/lockin.cpp` (`lockin_feed`, `reference_phase`), `engine/src/lockin.h`, `engine/src/nco.h`, `engine/apps/engine_main.cpp` (the `lockin_keep` loop), `engine/src/live.cpp` (`raw_separate`) |
| `sec:lockin-filters`, the filters | P17 (Eq. 12), P22 (Eqs. 26 to 29, Table 37, Figure 30), P26, P82.5 (Eq. 312, Table 186), P167.2 | I16.7 | `engine/src/lockin.cpp` (`lockin_set_demod`, `lockin_filter_figures`, `lockin_chain_figures`, `erlang_step_quantile`, `sync_frames`) |
| `sec:lockin-rate`, the output rate and the means before each output | P22 (Eq. 30), P26 (Eqs. 50 to 56) | I16.1, I16.2, I16.7 | `engine/src/lockin.cpp` (`min_rate`, `choose_D`, `means_whole`), `notes/framework/gain_stability.md` (its Section 1) |
| `sec:lockin-pll`, the phase-locked loop | P22 (Eqs. 31 and 32, Figure 31), P44.3 (Eq. 149), P44.6 (Eq. 429), P44.7, P78.5, P92.2 (Eqs. 343 and 345), P92.5 | I16.2, I16.3 | `engine/src/pll.h`, `engine/src/pll.cpp` (`set_gains`, `pll_feed`, `pll_frequency`, `start_tracking`) |
| `sec:lockin-feedback`, the offset, the delays and feedback through the interface | P18 (Table 27), P24.1 (Eqs. 41 and 42, Figure 38), P24.2, P24.3 to P24.6 (Eqs. 43 to 46) | I16.6, I16.7 | `gateway/src/delta.cpp`, `gateway/src/delta_est.cpp` (`delta_loop_estimate`), `engine/src/feedback.cpp` (`fast_feed`, `ctl_render`) |
| `sec:lockin-autophase`, Auto phase | P58 (Eqs. 239 to 241, Table 116), P59 | I16.8, I16.9 | `engine/src/lockin.cpp` (`ap_setup`, `ap_add`, `ap_apply`, `turn_demod`, `lockin_autophase_state`, `lockin_retune`) |
| `sec:lockin-stats`, the statistics of the history | P82.3 (Eq. 309), P103 (Eqs. 415 to 417, Table 243) | I16.3 | `engine/src/lockin.cpp` (`blk_add`, `blk_merge`, `lockin_stats`, `stats_rebuild`) |

### Equations

| Manual label | Design log | Manual label | Design log |
|---|---|---|---|
| `eq:li-demod` | Eq. 25 | `eq:li-lock-time` | — (P78.5) |
| `eq:li-product` | — (P22) | `eq:li-pll-noise` | Eq. 32 |
| `eq:li-nco` | — (`nco.h`; MT-085, Eq. 1) | `eq:li-float-step` | Eq. 343 |
| `eq:li-generator` | Eqs. 14 and 15 | `eq:li-rate-diff` | Eq. 429 |
| `eq:li-ratio` | — (`lockin_feed`) | `eq:li-delta` | Eq. 43 |
| `eq:li-offset-loss` | — (P22) | `eq:li-phase-slope` | — (P24.6) |
| `eq:li-sections` | Eq. 26 | `eq:li-delta-error` | Eq. 44 (and Eq. 45 in the text) |
| `eq:li-enbw` | Eq. 27 | `eq:li-drift` | Eq. 46 |
| `eq:li-noise` | Eq. 28 | `eq:li-loop` | Eq. 41 |
| `eq:li-2f` | Eq. 29 | `eq:li-crossover` | Eq. 42 |
| `eq:li-mean-leak` | Eq. 312 | `eq:li-pi` | — (`ctl_render`; I16.6) |
| `eq:li-rate` | Eq. 30 | `eq:li-autophase` | Eqs. 239 and 240 |
| `eq:li-means` | Eqs. 55 and 56 | `eq:li-autophase-wait` | Eq. 241 |
| `eq:li-pll-closed` | Eq. 149 (and `pll.h`) | `eq:li-stats` | — (P103) |
| `eq:li-pll-gains` | Eq. 31 (and Eq. 345 in the text) | `eq:li-welford` | Eq. 415 |
| | | `eq:li-chan` | Eq. 416 (and Eq. 417 in the text) |

### Figures and tables

| Manual label | Design log | File |
|---|---|---|
| `fig:li-bank` | Figure 29 (P22) | `../framework/figures/framework_lockin_bank.png` |
| `fig:li-filters` | Figure 30 (P22) | `../framework/figures/framework_lockin_filters.png` |
| `fig:li-pll` | Figure 31 (P22) | `../framework/figures/framework_lockin_pll.png` |
| `fig:li-loop` | Figure 38 (P24.1) | `../framework/figures/framework_feedback_loop_delay.png` |
| `tbl:li-filters` | Table 37 (P22) | — |
| `tbl:li-loop` | Table 27 (P18), its rows with the bank in the processing thread | — |
| `tbl:li-autophase` | Table 116 (P58) | — |

### Where the manual departs from the design log

- **A retuned generator tone** (`sec:lockin-demod`). P22 says that a retuned tone keeps the bank's filter running. The
  engine instead sets every demodulator on the tone again when a command moves the tone, which starts its filter again
  (`engine_main.cpp`, the `lockin_keep` loop; I16.8), and does not follow the controller's retunes (I16.6). The manual
  follows the engine. That the bank ignores the controller's retunes is read from the code (`publish_tone` runs only
  for commands), not checked.
- **The PLL's natural frequency** (`sec:lockin-pll`). The comment in `pll.cpp`'s `set_gains` gives
  $\omega_n/(2\pi) = 0.159\,B_L$ with 1.8° of detector lag. Eq. 345 gives $0.300\,B_L$, which
  $1.8856/(2\pi) = 0.3001$ confirms, and the detector's lag at $f_n$ is then $2\arctan(0.03) = 3.4°$. Only the comment
  is affected, no computed value; the manual follows Eq. 345.
- **The dBFS of the noise example** (`eq:li-noise`). P22's "−161.1 dBFS" is $20\log_{10}$ of the rms in FS. On the
  page's scale, where a full-scale sine reads 0 dBFS, the same value reads
  $20\log_{10}(\sqrt 2 \times 8.8\times10^{-9}) = -158.1$ dBFS; the manual gives that.
- **The rate's divisor** (`sec:lockin-rate`). P22 says that the engine raises the rate to Eq. 30's bound; it also rounds
  the rate up to a divisor of the sample rate (I16.1), as the manual says.
- **First-build results.** P22 quotes results of the first build ($7\times10^{-9}$ FS, $10^{-6}$ Hz,
  $2\times10^{-6}$ rad, a ratio within $5\times10^{-8}$) that are tighter than the tolerances of the engine's
  `check_lockin` ($2\times10^{-7}$, $10^{-4}$ Hz, $10^{-3}$ rad, $10^{-4}$). The manual quotes neither, only the
  simulations and records whose values it states.
- **Design text that the program has left behind.** P17's statement that the lock-in runs in Python; P22's idea of
  running the bank in the capture thread, which P24.2 replaced with two fast demodulators there; P24.2's results ring
  and its hold on an overload, where the fast path publishes only its newest output and has no overload flag; Table
  43's fast filters, where the program offers one section, or a one-period mean and one section, of any $\tau > 0$, 5 ms
  by default; P58's first rule for Auto phase, the mean over the statistics' window; and P92.1 to P92.4 and P103.1,
  superseded by P92.5 and by P103.3 and P103.4. The manual describes the program as built.
- **Line numbers in the design log.** P26, P82.3, P82.5 and P147.3 cite lines of `lockin.cpp` that have since moved;
  this map names functions instead.
- **Citations found only in the code.** The SR830 and Zurich Instruments manuals, the DLMF, MT-085, Borre et al. and
  Åström and Murray are cited in the engine's comments, not in the design log's list of references. The manual cites
  them with the pages and equations that the comments give.

## Chapter 9, the FRA page

### Sections

| Manual section | Design log | Interface note | Code and bubbles |
|---|---|---|---|
| `sec:fra-page`, the page and where its settings live | P45.7, P51, P86, P175.7, P175.8, P176, P176.11 | I13, I13.13, I13.14, I30.5, I30.6 | `frontend/web/fra.html`, `fra.js` (`FOLDABLE`, `renderHistory`, `displayResult`, `sendSettings`), `splitter.js`, `fra_history.js`, `gateway/src/state_defaults.inc` (`fra_settings`) |
| `sec:fra-page-setup`, setting up a measurement | P40, P46, P89, P90, P143.7, P173, P174 (typing numbers); `../framework/fra_impulse_review.md`, finding 1 | I13, I13.11, I13.12, I20.4, I22 | `fra.html` (the form and its bubbles), `fra.js` (`levelFields`, `syncLevelFields`, `levelDbfs`, `outputBoxes`, `fieldProblem`), `units.js`, `state_defaults.inc` |
| `sec:fra-page-run`, running a measurement | P89, P90 | I13, I13.2, I13.5 | `fra.js` (`showStatus`, the handlers of Run, Cancel and Align delay), `engine/apps/engine_main.cpp` and `engine/src/fra_run.cpp` (the refusals) |
| `sec:fra-page-external`, excitation from elsewhere | P176, P176.8 to P176.11 | I8.5, I13.14 | `fra.html` (the no-output line, Delay, Hits averaged, Window time constant and their bubbles), `fra.js` (`noOutput`, `freeMode`, `showState`, `fieldProblem`, `showStatus`, `externalText`), `fra_fit.js` (Q, window out), `engine/src/fra_run.cpp` (`fra_start_free`, `run_free`, `start_hits`, `run_hits`), `gateway/src/fra.cpp` (`x_result`) |
| `sec:fra-page-list`, the measurements list | P51.7, P88, P115, P169 | I13.3, I13.4, I30.6 | `fra_history.js`, `fra_import.js`, `fra.js` (`renderHistory`, `normalizeRows`, `relativeTo`, `limitVerdict`, the Save buttons), `gateway/src/fra.cpp` (an import's minimum phase) |
| `sec:fra-page-plots`, the plots | P28.1, P45, P46, P51.6, P144, P180 (Eq. 579, Table 412) | I13.15, I21, I30.5, I30.6 | `fra.js` (the plots, `drawPolar`, `timeDataForEntry`), `fra_math.js` (`groupDelay`, `loopMargins`), `nyquist_popup.js`, `gateway/src/fra_calc.cpp` (`fra_min_phase`, `fra_time_from_response`, `fra_time_from_impulse`) |
| `sec:fra-page-impulse`, the impulse, the gate and the room | P46, P47, P102, P106; the review's finding 1 | I13.3, I13.4, I13.6, I13.12 | `fra.js` (`drawImpulse`, `requestGate`, `gateErrorSpansOf`), `fra_math.js` (`gateErrorSpans`), `fra_decay.js`, `wf3dview.js` (P181.5, P181.6; I13.10, the pop-up's Projection), `gateway/src/fra_calc.cpp` (`fra_impulse_gate`) |
| `sec:fra-page-fit`, the curve fit | P111.15, P113 to P118, P120, P146 | I13.8, I13.9 | `fra_fit.js`, `polezero.js`, `fra_export.js`, `gateway/src/pz_fit.cpp` |
| `sec:fra-page-refine`, automatic refinement and the automatic level | P89, P108.10, P143.7, P173 | I13.5, I13.7, I13.11 | `refine_ui.js`, `auto_level_ui.js`, `engine/src/refine.h`, `engine/src/auto_level.h` |
| `sec:fra-page-rest`, a frequency response from a program | P50.11, P174, P176.8 to P176.12 | I13, I13.5, I13.13, I13.14, I39 | `gateway/src/fra.cpp` (`fra_handle`, the start, the replies), `fra_calc.cpp` (the gate), `fra_fit.cpp`, `files.cpp` (`fra_columns`); `frontend/examples/rest_fra_example.py`, `rest_fra_progress_example.py` |
| `sec:fra-page-procedures`, measurements step by step | P28.1, P46, P89 | I13 | — |
| `sec:fra-page-pitfalls`, what spoils a frequency-response measurement | P46 (its live results), P88.4, P89.5; the review's finding 1 | I13 | — |

`tbl:fra-page-rest-start` and `tbl:fra-page-rest-rows` have no counterpart in the design log; they gather I8's `fra`
rows and I13 with the code named in the row of `sec:fra-page-rest` and `engine/src/results_layout.h`.

### Figures

| Manual label | Design log | File |
|---|---|---|
| `fig:fra-page` | — (taken live) | `figures/ch09_page.png` |
| `fig:fra-setup` | — (taken live) | `figures/ch09_setup.png` |
| `fig:fra-list` | — (taken live) | `figures/ch09_list.png` |
| `fig:fra-export` | — (exported by the page, P170) | `figures/ch09_export_magnitude.png` |
| `fig:fra-impulse` | — (taken live) | `figures/ch09_impulse.png` |
| `fig:fra-gate` | — (taken live) | `figures/ch09_gate.png` |
| `fig:fra-fit` | — (taken live) | `figures/ch09_fit.png` |
| `fig:fra-drive` | — (exported by the page, P170) | `figures/ch09_export_drive.png` |

### Where the manual departs from the notes

- **Panels that fold.** I13 and P45.7 name Coherence, SNR and Distortion as the panels that fold; the page also folds
  Stimulus level, Room acoustics, STI and Time response (`fra.js`, `FOLDABLE`). The manual follows the page.
- **Normalisation, gain only.** I13's bullet for one input says that the normalisation divides the complex response,
  and P88.3 sets the phase at 1 kHz to 0°; P115 divides the gain only, as the program does and the manual says.
- **The Sequence order.** P40.1 gives 10 to 17; the page and the engine take 4 to 19, and 5 to 19 for the MLS.
- **The buttons of the list.** P46's "Save CSV" of the Distortion plot and P47's "Save CSV" of the room panel are the
  list's Save harm. and Save room (I13.3, I13.4); I13.3 places Save harm. after Save norm., where the page's order is
  that of [@tbl:fra-buttons]. The manual follows the page.
- **Design text the page has left behind.** I30.5's stored response and its Range "(auto, ±2, ±5, ±20)", whose first
  choice now reads All points; I30.6's Relative to Ref list, which Ref alone replaced (P51.7); I21.1's group delay taken
  modulo 360°, which the impulse methods' continuous phase replaced (the review's finding 2); I22.6's level sweep on this
  page, now the Sweeps page's; P111.14 and P111.15's floor of 0 and a fit entry that is not picked (now 0.003, P120, and
  picked at once, P146.6); P108.7's insertion choice and extreme-test switch (the popup of P108.10); P144.5's click that
  moves the Nyquist pop-up's cursor (the pointer moves it, P144.7, in `nyquist_popup.js`); P46's "default sweep" level
  of −16 dBFS, the live run's, where the page's default is −24 dBFS. The manual describes the page as built.
- **The STI's upper sweep edge.** The STI panel's bubble says 11.2 kHz, the Levels dialog's bubble 11.3 kHz and I13.6
  and the Generator's bubble 11.22 kHz; the 8 kHz octave's edge is $1000 \times 10^{1.05} = 11\,220$ Hz (`sti.cpp`),
  which the manual gives.
- **The pictures are taken live, not drawn** (choices M6c and M12a), in two sets. The impulse and the gate
  ([@fig:fra-impulse], [@fig:fra-gate]) come from `manual_chapters/ch09_screenshots.py`, which runs an engine and a
  gateway of their own instance and plays a logarithmic sweep of 2 s through a laptop's own speaker and microphone at
  the default −24 dBFS; their levels and times are that room's and that laptop's. The user chose that the examples of
  the frequency response and the curve fit use no room response (2026-12-29, "let's not use the measured room
  response (but keep for STI etc)") but a real measurement on the Linux test computer from 100 Hz to 60 kHz, with the
  automatic level and the automatic refinement. The other six pictures come from `manual_chapters/fra_pictures.py`
  there: an engine and a gateway of their own instance on its USB interface (the E2x2) at 192 kHz in exclusive mode,
  through an RC network that the user wired from output 1 to input 1 for the example, the stepped sine with the page's
  other defaults, and the curve fit with the dialog's defaults, added to the list. The script waits 35 s after the
  streams open and clears the streams' counters just before the run. A first take had the interface slip (the
  header's "runs of exact zeros in the input", framework_plan.md, Section 77), and its fit came out at 7 poles and 7
  zeros with nearly cancelling pairs at the two lowest points, 100.4 Hz with $Q$ of 242 and 139.7 Hz with $Q$ of
  $143\,395$;
  the takes without a slip fitted 3 poles and 3 zeros. The captions' numbers come from `ch09_rc_numbers.py` on the
  result that the final take saved, and from the dialog's own lines. Both scripts send change events that bubble: the
  page sends its settings from the form's change listener, and a field whose change the gateway never received is set
  back at the gateway's next state message.

### Program text and behaviour found while writing, for the user to decide

These are the program's, not the manual's; the manual describes what the page does and quotes what it shows.

- **Fixed (ui_audit.md, FRA-21).** The Distortion plot's bubble (`fra-dist-help`) ended with a "Save CSV" that the
  panel no longer has; it now names the list's Save harm.
- **Fixed (FRA-22).** A curve fit's entry, when picked, gave the result bar "kept by Store before the history: gain and
  phase of H1 only", the text of a response kept by the old Store, since its result also carries `stored_only` and
  `displayResult` tested that first. It now reads, for example, "Measurement 7 · fit of #5: a model of 3 poles and 1
  zero, at the frequencies of #5".
- **Fixed (FRA-23).** The page accepted a Start, Minimum dwell, Sweep, Trigger timeout and Decay tail of 0 and a trigger
  level under $10^{-5}$ FS in size, which the engine refuses (`fra_run.cpp`); Run now refuses them in the engine's words,
  for the fields the method uses, and the engine's "Stop must be above start." stays behind the page's own check. The
  manual's Run paragraph says so.
- The STI Levels dialog's progress line shows another page's STI reply too (`sti.status.message` without
  `ScmReplies.mine`; I8.3).
- One point without a signal reads "1 points had insufficient signal." (`showStatus`).
- The setup line says "No output stream running: open it from Scope and spectrum.", while the streams are opened in the
  Settings dialog alone (`settings.js`, its head comment); the manual's procedure names the Settings dialog.
- **Not a problem (the user, 2026-12-29).** While the Impedance page measures, this page's Cancel stays enabled and
  would cancel that run: the status phase is set before the page returns for the Impedance page's run (`fra.js`), and
  the gateway's cancel checks no origin (`gateway/src/fra.cpp`). Left as it is.
- The STI's upper edge is written 11.2, 11.3 and 11.22 kHz in three bubbles.
- With six outputs, as the E2x2 gives, the row of the Stimulus outputs' tick boxes runs past the side column's
  320 pixels: box 4 is cut at the column's edge and the column scrolls sideways ([@fig:fra-setup]).
- The curve fit with its defaults on a stepped sine of 21 points through a laptop's speaker and microphone in a room,
  made for the chapter's first pictures: the Max Order climb ran out of points at 18 poles and 18 zeros,
  $\chi^2_\nu$ 303, and the closest fit holds pole pairs at 150 Hz and 252.4 Hz with real parts of $-2\times10^{-21}$ and
  $-4\times10^{-24}$, $Q$ of $3.5\times10^{22}$ and $3.6\times10^{25}$: Stable poles bounds a pole's real part at 0, and
  the refinement brings the pairs to that bound to follow single points. The dialog's message names the 150 Hz
  resonance's missing points and suggests the automatic refinement, which cannot help a resonance that narrow.
- **Found while writing the REST section** (`sec:fra-page-rest`), for the user to decide:
  - A start reads its own message alone and takes 0 for a field it leaves out (`fra.cpp`, the start): a start without
    `dbfs` plays at 0 dBFS, full scale, and one without `settle_ms` or `dwell_ms` uses 0. The page always sends them;
    a program may not. The section tells a program to send every field; whether the gateway should refuse a start
    without a level, or take the page's form for a field left out, is the user's to decide.
  - The start's `output` must be present but is not used: the run is measured against the lowest output of the mask.
    The two example programs took `--output` and sent it as `output`, so that it chose nothing unless `--outputs` was
    given too. Fixed for the examples, as the user asked: they no longer take `--output`, send the lowest output of
    the mask in force and name it (P50.11). The gateway is left as it is, as the user chose, since a start cannot crash
    it: the gateway never sends `output` to the engine, and the engine refuses a mask naming an output the stream lacks
    with "Invalid stimulus outputs." before using its lowest output (P50.11).
  - The gateway also takes the actions `time_response` and `min_phase`, with the replies `fra_time` and
    `fra_min_phase`, which the page uses and the interface note does not describe; I8's `fra` row lists only start,
    cancel, gate, fit and fit_cancel, and not settings, align, forget and decay (I13.5, I13.10 and I36.1 have those).
  - I8's `fra_gate` row leaves out `filter_corrected`, `equaliser_corrected` and `partial`; I36.1's list of the kept
    form leaves out `align_s`, `delay_ms`, `hits`, `tau_w_s` and `auto_level`.
  - I39 does not say that an impulse's samples come from `GET /fra/impulse/{run}`, outside `/api/v1/`, nor that the
    gated response of an impulse comes only from a `gate` request.
  - An independent read of the section against the code corrected the draft: the messages exempt from the view's rule
    (`settings`, `fit`, `fit_cancel`, `fra_outputs`, and `align` and `forget` with the view `sweep`); what a start
    without `dbfs` plays (full scale under the default level limit, the automatic level's `start_dbfs` when it is on);
    which fields "Invalid measurement settings." covers; the stages that `done` and `total` count; the free run's end;
    `norm_deg`, 0; the last result of a cancelled or failed run, which keeps `partial`; `offset_frames`; `snr_db` and
    `fra_room` only where they apply, and `fra_sti`; when the page sends a gate; the gateway's `min_phase`,
    `time_response` and `decay`, and the results it keeps; the align's mask; the fit's `delay` in seconds; and the
    example programs' `--outputs` and `--save`.

### What the review against the code found

A reader checked the draft against the code (read only), claim by claim, giving the file and line of each. Claims 2,
3, 5 to 7, 10 to 12, 15 to 22, 24, 27, 29 to 34 and 36 were checked again in the code or the design log and held; the
others rest on the file and line that the reader gave. Each is fixed in the chapter unless the line says otherwise;
the draft's line numbers are not kept.

1. The external trigger divides nothing with one input: its recorded response is the impulse.
2. The impulse, gate, room and STI panels follow Method and the newest impulse, not the measurement shown.
3. The logarithmic sweep lasts about Sweep (s), rounded to stay synchronised.
4. The run's length is the tooltip of Periods averaged; the two examples are its information bubble's.
5. With one input, the time stamps place the reference for the impulse methods only; the stepped sine's reference is
   the generated tone with the delay kept or found.
6. The engine adds the 1 kHz step only where 1 kHz is not a point, hidden outside Start to Stop; the gateway divides.
7. A positive level entry is turned negative only in dBFS, where the field's top is 0 or below (`units.js`).
8. Under pascals the level field reads "Stimulus level (dBV)"; an output without a factor keeps "Stimulus peak
   (dBFS)".
9. The Units icon's text ends with " Calibration NAME.".
10. The filtered-input line lies under its tick box, shown while the measurement shown was so corrected.
11. "Measured N of M steps." counts the 1 kHz step only where 1 kHz is not a point.
12. Only a failed run is in the error colour; "Measurement cancelled." is in the ordinary colour.
13. A row from another day shows the date before the time.
14. The outline marks the measurement picked last that is still shown; hiding it passes the outline back.
15. An imported row and a fit's row end with " · HH:MM"; a fit relative to a reference adds " relative to #R, times
    #R".
16. to 20. Quoted examples formatted as the code formats them: "2 kHz to 20 kHz", "200 Hz to 5 kHz", "8.000 kHz",
    "1000.0 Hz … #5 H2", "1.250 kHz" and "4.800 kHz".
21. Smoothing averages the group delay linearly with the magnitude's weights.
22. View has four choices, Measured, Meas. + min, Minimum and Excess, and the Group delay plot follows it.
23. An imported entry saves as `fra-N.csv`; the CSV's columns in physical units come under volts or pascals, not for
    a normalised gain.
24. The loop plot's line reads "Nearest to −1: D at F, sensitivity peak S dB"; "6 dB is a usual limit" is its bubble's.
25. The Time response uses the impulse measured only for the newest impulse; its View and line were added.
26. The Decay views' Case list reads Room and Speaker.
27. The STI's upper edge is 11.22 kHz (above).
28. The fit dialog's first line starts with the list row's text and adds " · no SNR" where the data have none.
29. The table list's three forms, the free tables' buttons and "Fits dashed outside their band" were added; roots
    outside the region are grey in the table, not on the map.
30. The extreme test halves an interval; points in proportion to the change belong to the threshold and phase tests.
31. The Phase test's 30° is its own field, Phase step (°); Points added at most takes 0 for no limit.
32. The streams are opened in the Settings dialog, behind the header's gear.
33. The STI table notes octaves partly outside the band and an INR under 20 dB; the narrow-band note is the Room
    acoustics table's.
34. The refusals and endings "Start: above 0 Hz.", "Stop must be above start.", "Peak above the level limit.", "Rate too
    low to normalize.", "Too many points for auto level.", "Auto level needs a reference.", "The response was too
    weak.", "External trigger timed out." and "Delay aligned." were added; Run is not disabled by a rate mismatch under
    External trigger.
35. The STI's levels are kept by the gateway and saved in presets, apart from a recording's name; the separator's arrow
    keys, the two-input legend, the Range of the loop plot and the STI dialog's controls were added.
36. The −30 dBc of the pitfalls is the design log's live result (P46), now quoted as that, not a rule.

Left as they are: the HP 3562A's pages, which the design log cites (P143.1, Table 342) though the code cites the
3563A alone; and the Cancel of the Impedance page's run, which is a program matter (above).

## Chapter 23, the frequency response

### Sections

| Manual section | Design log | Interface note | Code |
|---|---|---|---|
| `sec:freq-response`, the chapter's conventions | P18 (Eq. 14), P24.3, P40.4 (Eq. 129) | I13 | `engine/src/demod.h`, `engine/src/fra.h` |
| `sec:fr-stepped-one`, the stepped sine with one input | P18 (Eqs. 14 and 15), P24.3, P24.4 (Eqs. 43 to 46), P24.6, P57, P89 (Eqs. 328 to 334, 354 and 355, Table 211, Figure 231), P90.2, P115, P143.7, P29.6 (Eq. 82) | I13, I13.2, I13.5, I13.11 | `engine/src/fra_run.cpp` (`prepare_steps`, `stage_stepped`, `run_steps`), `engine/src/fra.cpp` (`fra_stepped_point`), `engine/src/xcorr.cpp` (`estimate_delay`, `estimate_pilot_delay`), `engine/src/delay_fraction.h`, `engine/src/demod.h`, `engine/src/harmonics.h`, `engine/src/sample.h`, `engine/src/nco.h`, `engine/src/generator.cpp` (`add_stepped_sine`), `engine/apps/engine_main.cpp` (`fra_pilot_search`), `gateway/src/fra.cpp` (`fra_unfilter`, `cal_fra_correct`, `fra_renormalize`), `frontend/web/fra_math.js` (`fraGainScale`) |
| `sec:fr-stepped-two`, the stepped sine with two inputs | P45 (its opening), P175 (Eqs. 572 to 574), P175.7, P175.8 | I13, I13.1, I13.13 | `engine/src/fra.cpp` (`fra_stepped_pair`), `engine/src/fra.h`, `engine/src/fra_run.cpp` (`run_steps`) |
| `sec:fr-dwell`, the dwell for each point | P90 (Eqs. 335 to 339, Figure 234), P90.3 | I13 | `engine/src/fra_run.h` (`fra_step_dwell_s`), `frontend/web/fra.js` (`dwellText`), `gateway/src/sweep_calc.cpp` (`sweep_step_dwell_s`) |
| `sec:fr-impulse`, the impulse methods | P40 (Eqs. 124 to 129, Table 80, Figures 107 to 109), P40.4, P40.7, P46, P167 (Table 391, rows 3, 4 and 8) | I13, I13.2, I13.12 | `engine/src/fra.cpp` (`regularised_divide`), `engine/src/fra_run.cpp` (`prepare_sweep`, `run_sweep`, `run_external`, `fra_excitation_amplitude`), `engine/src/generator.cpp` (`gen_sweep_frames`, `gen_sweep_phase`, `gen_add_sweep`, `gen_add_periodic_noise`, the MLS's taps) |
| `sec:fr-external`, excitation from elsewhere: the averages per FFT bin | P176 (Eqs. 575 to 577), P176.9 (Eq. 578), P176.11 | I13.14 | `engine/src/xspectrum.cpp` (`xspec_feed`, `xspec_equivalent`, `xspec_add_record`), `engine/src/fra_run.cpp` (`publish_x`, `force_window`, `take_record`), `frontend/web/fra_fit.js` |
| `sec:fr-harmonics`, harmonic responses from a synchronised sweep | P46 (Eqs. 164 to 173, Figure 128), P102 (Eqs. 407 to 414, Figure 287) | I13.3, I13.12 | `gateway/src/sweep_harmonics.cpp` and `.h`, `engine/src/fra_run.cpp` (`sweep_harmonics_before`) |
| `sec:fr-snr`, the signal-to-noise ratio of a measured response | P45 (Eqs. 154 to 163, Tables 88 and 89, Figures 121 to 124), P45.8 | I13 | `engine/src/fra.cpp` (`fra_stepped_snr`), `engine/src/fra_run.cpp`, `gateway/src/fra_calc.cpp` (`fra_impulse_gate`), `engine/diagnostics/fra_snr_checks.cpp` |
| `sec:fr-gate-norm`, gating, normalisation, the loop's margins and comparisons | P88 (Eq. 327, Table 210, Figure 230), P115 (Eq. 471), P167 (Table 391, row 28); `../framework/fra_impulse_review.md`, findings 1, 2 and 4; P180 (Eq. 579) | I13, I13.12, I13.15 | `gateway/src/fra_calc.cpp` (`fra_impulse_gate`, `fra_excitation_band`, `fra_min_phase`, `fra_time_from_response`, `fra_time_from_impulse`, `fra_smooth_fractional_octave`), `engine/src/fra_run.cpp` (`fra_sweep_unity`, `fra_periodic_unity`), `frontend/web/fra_math.js` (`responseAt`, `normalizeRows`, `gateErrorSpans`, `smoothFractionalOctave`) |
| `sec:fr-margins`, group delay and the loop's margins | P28.1 (Eqs. 67 to 71, Table 53), P51.6 (Eqs. 203 and 204) | I21, I21.1 | `frontend/web/fra_math.js` (`loopMargins`, `groupDelay`, `marginsShift`, `loopPoints`), `frontend/web/fra.js` (`drawPolar`) |
| `sec:fr-limits`, responses relative to a reference, and limit lines | P51.7 (Eqs. 205 to 207) | I30.6 | `frontend/web/fra_math.js` (`interpLog`, `relativeTo`, `limitVerdict`) |
| `sec:fr-refine-level`, automatic refinement and the automatic level | P108 (Eqs. 440 to 444, Tables 255 to 258, 265 and 266, Figures 330, 331 and 343), P108.10, P143 (Eqs. 523 to 525, Figure 418), P143.7, P173 (Eq. 570) | I13.7, I13.11 | `engine/src/refine.h`, `engine/src/auto_level.h`, `engine/src/fra_run.cpp` (`pass_frequencies`), `frontend/web/refine_ui.js` |

### Equations

| Manual label | Design log | Manual label | Design log |
|---|---|---|---|
| `eq:fr-grid` | — (`prepare_steps`; the Magnitude bubble) | `eq:fr-hband` | Eq. 168 |
| `eq:fr-ref-phase` | — (`nco.h`, `run_steps`) | `eq:fr-hlimits` | Eq. 169 |
| `eq:fr-xcorr` | — (`estimate_delay`) | `eq:fr-thd` | Eq. 170 |
| `eq:fr-parabola` | — (`estimate_delay`) | `eq:fr-hbefore` | Eq. 171 |
| `eq:fr-quality` | — (P89.3, unnumbered) | `eq:fr-hnoise` | Eq. 172 |
| `eq:fr-q-sigma` | Eq. 328 | `eq:fr-hfloor` | Eq. 173 |
| `eq:fr-accept` | — (P89.3) | `eq:fr-snr` | Eq. 154 |
| `eq:fr-false-alarm` | Eq. 355 (and Eqs. 329 and 330 in the text) | `eq:fr-snr-sigma` | Eq. 155 |
| `eq:fr-q-signal` | Eq. 331 | `eq:fr-snr-segments` | Eq. 156 |
| `eq:fr-weakest` | Eq. 332 | `eq:fr-snr-est` | Eq. 157 |
| `eq:fr-cross` | — (P24.6) | `eq:fr-snr-unbiased` | — (P45.2, in words) |
| `eq:fr-sine` | — (`demod.h`; IEEE 1241, Annex B.1) | `eq:fr-alt` | Eq. 159 |
| `eq:fr-normal` | — (`demod_result`) | `eq:fr-alt-dh` | Eq. 160 |
| `eq:fr-h-one` | — (`run_steps`; the Magnitude bubble) | `eq:fr-sweep-noise-time` | Eq. 161 |
| `eq:fr-thd-stepped` | — (`harmonics.h`) | `eq:fr-sweep-extra` | Eq. 162 |
| `eq:fr-units` | Eq. 82 | `eq:fr-snr-gated` | Eq. 163 |
| `eq:fr-spectra` | — (I13; `fra_stepped_pair`; Herlufsen, Eqs. (2.7) to (2.9)) | `eq:fr-taper` | — (`fra_impulse_gate`) |
| `eq:fr-h12` | — (I13; `fra.h`; Herlufsen, Eqs. (4.4), (4.7) and (4.8), and p. 16) | `eq:fr-gate` | — (`fra_impulse_gate`; review finding 2) |
| `eq:fr-h12-bias` | — (derived here; Herlufsen, Eqs. (4.13), (4.16), (4.26) and (4.27)) | `eq:fr-unity` | — (review finding 1) |
| `eq:fr-coh-bias` | — (derived here; I13 states the value) | `eq:fr-norm` | Eq. 471 |
| `eq:fr-dwell` | Eq. 335 | `eq:fr-norm-interp` | Eq. 327 |
| `eq:fr-run` | Eq. 336 | `eq:fr-gd` | Eq. 71 |
| `eq:fr-run-before` | Eq. 337 | `eq:fr-margins` | Eqs. 67 and 68 |
| `eq:fr-regdiv` | Eq. 125 | `eq:fr-injection` | Eq. 69 |
| `eq:fr-regdiv-bias` | — (`regularised_divide`; review finding 1) | `eq:fr-interp-error` | Eq. 70 |
| `eq:fr-logsweep` | Eq. 164 | `eq:fr-nyquist` | Eq. 203 |
| `eq:fr-avg` | Eq. 124 | `eq:fr-sensitivity` | Eq. 204 |
| `eq:fr-wrap` | Eq. 126 | `eq:fr-ref-interp` | Eq. 205 |
| `eq:fr-periodic-noise` | Eq. 127 | `eq:fr-relative` | Eq. 206 |
| `eq:fr-periodic-multisine` | Eq. 128 | `eq:fr-limit` | Eq. 207 |
| `eq:fr-rms-level` | Eq. 129 | `eq:fr-minphase` | — (`fra_min_phase`; Bode, Eq. 14-11) |
| `eq:fr-hshift` | Eqs. 165 and 410 | `eq:fr-smooth` | — (`smoothFractionalOctave`; the Magnitude bubble) |
| `eq:fr-hsum` | — (P46) | `eq:fr-refine-split` | Eq. 440 |
| `eq:fr-hlinear` | Eq. 413 | `eq:fr-refine-extreme` | Eq. 443 |
| `eq:fr-hd` | Eq. 166 | `eq:fr-refine-phase` | Eq. 441 |
| `eq:fr-hd-poly` | Eqs. 408 and 409 | `eq:fr-refine-trend` | Eq. 442 |
| `eq:fr-hwindow` | Eq. 167 | `eq:fr-refine-noise` | Eq. 444 |
| `eq:fr-level` | Eq. 523 | `eq:fr-clip-share` | Eq. 525 |
| `eq:fr-level-units` | Eq. 570 | `eq:fr-ratio` | Eq. 572 (P175, after the manual) |
| `eq:fr-ratio-error` | Eq. 573 (P175) | `eq:fr-ratio-gain` | — (derived here) |
| `eq:fr-ratio-bias` | Eq. 574 (P175) | `eq:fr-ratio-db` | — (derived here) |
| `eq:fr-x-averages` | — (Herlufsen's Eqs. (2.4), (2.5) and (2.7)) | `eq:fr-x-oc` | Eq. 578 (its first line) |
| `eq:fr-x-equivalent` | Eq. 578 | `eq:fr-x-delay` | Eq. 576 |
| `eq:fr-x-snr` | Eq. 575 (its right side) | `eq:fr-x-window` | Eq. 577 |

### Figures and tables

| Manual label | Design log | File |
|---|---|---|
| `fig:fr-align` | Figure 231 (P89.3) | `../framework/figures/framework_fra_align_threshold.png` |
| `fig:fr-dwell` | Figure 234 (P90.2) | `../framework/figures/framework_fra_dwell.png` |
| `fig:fr-periodic` | Figure 109 (P40.2) | `../framework/figures/framework_periodic_noise.png` |
| `fig:fr-sweep-tf` | Figure 287 (P102) | `../framework/figures/framework_sweepharm_timefreq.png` |
| `fig:fr-sweep-response` | Figure 128 (P46) | `../framework/figures/framework_sweepharm_response.png` |
| `fig:fr-norm` | Figure 230 (P88.4) | `../framework/figures/framework_fra_norm_interp.png` |
| `fig:fr-refine` | Figure 343 (P108.10) | `../framework/figures/framework_refine_built.png` |
| `fig:fr-level` | Figure 418 (P143.1) | `../framework/figures/framework_auto_level_example.png` |
| `tbl:fr-pilot` | Table 211 (P89.3), the values it lacks worked out by `manual_chapters/ch23_numbers.py` | — |
| `tbl:fr-snr-checks` | Table 89 (P45.8), with the tolerances of `engine/diagnostics/fra_snr_checks.cpp` | — |
| `tbl:fr-gate-error` | `../framework/fra_impulse_review.md`, the calculated example of finding 1 | — |
| `tbl:fr-norm` | Table 210 (P88.4) | — |
| `fig:fr-estimators` | — (drawn for the manual by `manual_chapters/fig_ch23_estimators.py`) | `figures/ch23_estimators.png` |
| `tbl:fr-ratio` | — (`manual_chapters/ch23_ratio_numbers.py`) | — |

### Herlufsen's review, the source of the estimators and the coherence

The user asked for a source for $H_1$, $H_2$ and the coherence, and supplied the PDF of Brüel & Kjær's Technical Review
No. 1, 1984: 60 pages, the article on its printed pages 3 to 56, each printed page two less than the file's page. It
was read in full as rendered pages. The bibliography links the copy that the Internet Archive captured on 7 June 2024,
as the user chose. What it gives, and how `sec:fr-stepped-two` uses it:

- $H_1 = G_{AB}/G_{AA}$, Eq. (4.4), $H_2 = G_{BB}/G_{BA}$, Eq. (4.7), and $H_1/H_2 = \gamma^2$, Eq. (4.8), all on p. 27,
  where `engine/src/xspectrum.h` places them; `eq:fr-h12` is the same with the reference as channel A.
- The coherence $\gamma^2 = \lvert G_{AB}\rvert^2/(G_{AA}\, G_{BB})$, printed without a number on p. 16, and on p. 17
  the statement that it measures from 0 to 1 the linear relationship of the two signals at each frequency, as the
  squared correlation coefficient of Eq. (3.8). Compared with `eq:fr-h12`: the same quotient, with the conjugate on the
  first channel as in his cross spectrum, Eq. (2.7), p. 9. His division by the number of records and the one-sided
  factor 2 of Eqs. (2.8) and (2.9), p. 10, which the program's sums leave out, cancel in the quotient. His spectra are
  expected values (Eqs. 2.4, 2.5 and 2.7), and he defers the errors of a finite number of averages, on pp. 9 and 28, to
  a Section 9 that this first part does not hold, so the bias of four segments, `eq:fr-coh-bias`, stays the manual's
  own derivation.
- The optimum estimates: $H_1$ minimises the noise at the output (p. 29, after his Ref. [4], J. S. Bendat and A. G.
  Piersol, *Engineering Applications of Correlation and Spectral Analysis*, 1980), and $H_2$ is the optimum with noise
  at the input, by viewing the system backwards (Appendix A, Eqs. (A.3) and (A.4), pp. 55 and 56); these are the
  chapter's two least-squares fits. He credits the insensitivity of $H_2$ to noise at the input to his Ref. [5], L. D.
  Mitchell's paper in the *Journal of Mechanical Design* 104, 1982 (p. 32). Neither reference was read here.
- The biases: noise at the output, Eqs. (4.12) and (4.13), p. 29; at the input, Eqs. (4.16) and (4.17), pp. 31 and
  32; at both, Eqs. (4.26) and (4.27), p. 35, with $\lvert H_1\rvert \le \lvert H\rvert \le \lvert H_2\rvert$,
  Eq. (4.29), p. 36. They match `eq:fr-h12-bias` with his $G_{VV} = \lvert H\rvert^2 G_{UU}$. The chapter's noise
  letters now follow his, $M$ on the reference (his input) and $N$ on the response (his output); the first version of
  the chapter had them the other way round.
- Three misprints in the source, which the chapter does not follow: the middle member of Eq. (4.16) has $G_{NN}$
  where $G_{MM}$ is meant (p. 31); the summary writes $H_1 = G_{BA}/G_{AA}$, against Eq. (4.4) (p. 41); and
  Eq. (A.4) writes $G_{BB}/G_{AB}$, where Eq. (A.3) gives $G_{BB}/G_{BA}$ (p. 56).
- The locators in the engine's comments (`xspectrum.h`, `spectrum.h`, `spectrum.cpp`) hold: Eq. (2.7) on p. 9,
  Eqs. (2.8) and (2.9) on p. 10, the coherence on p. 16, Eq. (4.15) on p. 30, and the equations of Sections 4.2 and
  4.3 above.

### Where the manual departs from the design log

- **Normalisation at 1 kHz** (`sec:fr-gate-norm`). I13's bullet for one input says that the normalisation divides the
  complex response, and P88.3 sets the phase to 0° at 1 kHz; P115 divides the gain only, as the engine, the gateway
  and the page do (`fra.cpp`, `normalizeRows`, `fra_unfilter`, `fra_renormalize`). The manual follows P115.
- **The speech-shaped noise** (`sec:fr-impulse`). I13.12 and the review's finding 1 say that the speech-shaped noise
  holds IEC 60268-16's seven octaves; the FRA's excitation is the first-order shape of 150 Hz and 500 Hz over the whole
  band played (`gen_add_periodic_noise`; P167, Table 391, row 8), while the standard's spectrum is the Generator's STI
  noise. The manual follows the code, so that the Excite margins widen it as they widen the other noises.
- **Superseded numbers.** P40.1's Sequence order of 10 to 17 (now 4 to 19, 5 to 19 for the MLS); P45.7's table of 11
  rows (now 13, P143.8); P45.4's limit of $2^{20}$ frames for the sweep's noise record (removed, Table 118); P89.3's
  first limit of 0.02 and P89.8's search of the buffering plus 2 s (now $6/\sqrt{N_\mathrm{p}}$ and plus 0.5 s,
  P89.9); P108.5's finest spacing of 1/100 (now 1/200, P108.10); and P108.9's statement that a run with a reference
  input plays no pilot, which P108.10 corrects. The manual gives the values the program uses.
- **The harmonics' band** (`sec:fr-harmonics`). P46 takes $L$, $K$ and the limits of Eq. 169 from Start and Stop; the
  program takes them from the band played (I13.12), the gateway with $K = \min(5, \lfloor f_{2,\mathrm{ex}}/
  f_\mathrm{lo}\rfloor)$ and the engine's lead with $\lfloor f_{2,\mathrm{ex}}/f_{1,\mathrm{ex}}\rfloor$, which never
  keeps less. The page's bubble for the impulse plot still gives $L$ and $K$ from Start and Stop, the same at the
  default margins of 0. The manual follows the gateway.
- **Group delay and the margins** (`sec:fr-margins`). P28.1 and I21.1 take each phase step modulo 360°; for impulse
  results the page uses the gateway's continuous phase (the review's finding 2). The manual says so.
- **The clip test** (`sec:fr-stepped-one`). I13.11 and P143.7 give $\lvert x\rvert \ge 0.99999$ for every format; the
  engine counts a 16-bit input's rail codes instead (`sample_at_full_scale`), which only the scripts' index records.
  The manual follows the engine.
- **Results against tolerances.** The design log reports results, such as gains within $10^{-8}$ dB, that are much
  tighter than the checks' tolerances (0.01 dB); [@tbl:fr-snr-checks] gives both, and elsewhere the manual quotes the
  results only as what one run showed.
- **The coherence's bias and the estimators' biases** (`sec:fr-stepped-two`). I13 states that unrelated signals read
  about $1/M = 0.25$ without a source; the manual derives it, since Herlufsen's first part leaves the errors of few
  averages to a later section. The biases of $\hat H_1$ and $\hat H_2$ are derived in the manual and cited to
  Herlufsen's Sections 4.2, 4.3 and 4.5.
- **The ratio of the mean amplitudes** (`sec:fr-stepped-two`). The manual compared $\hat H_1$ and $\hat H_2$ with
  dividing the two inputs' mean demodulated amplitudes first, as the user asked, with its own derivation and a Monte
  Carlo of four segments (`manual_chapters/ch23_ratio_numbers.py`, 25 checks; the figure's markers come from
  `manual_chapters/fig_ch23_estimators.py`, with another seed); the design log took the comparison into P175 with
  the ways of adding it to the program. The program computes $\hat H_1$, $\hat H_2$ and $\gamma^2$; the user chose
  (2026-12-29) to add $\hat H_\mathrm{r}$, computed from whole-window fits of both inputs and shown as a third curve
  named Hr (P175.7), built as P175.8 records: the chapter's subsection, which analyses the four segments' sums,
  adds the whole-window form the program computes, whose noise for white noise is that of the mean of the
  segments' fits, so that its bias is the same; Chapter 9 says how the plots draw it and which columns Save writes.
- **The sources of the synchronised sweep.** The design log's reference [A6] lists L. Simon before P. Lotton; the
  DOI's record at Crossref, `fra.h` and `fra.cpp` have Novak, Lotton and Simon, which the bibliography follows, while
  the comment in `sweep_harmonics.cpp` has the design log's order. The design log cites [A6] at its Eqs. 10, 33 and
  34, and `fra.h` at the numbers of the HAL manuscript; neither version could be read here (HAL refuses automated
  access), so the manual cites the paper without equation numbers. Farina's preprint was read: the sweep and its
  harmonics' lead $\Delta t = L\ln N$ are on its printed p. 6, the linear deconvolution and the linear sweep's law on
  p. 5, and the linear sweep's smear on pp. 4 and 5.
- **Added from the code.** The outline's Section 23.7 does not list the minimum phase, the smoothing and the time
  response of a stepped result; the manual adds them from `fra_calc.cpp` and the Magnitude bubble.
- **Worked numbers.** `manual_chapters/ch23_numbers.py` recomputes every number the chapter substitutes, beside the
  value the chapter or the design log states.
- **Slips in the design log that the manual does not follow.** P45.4's example of the sweep's noise record, 1.63 s and
  a run of 5.3 s, holds for the linear sweep; for the page's default logarithmic sweep the noise span is $a + b'$,
  2.30 s, and the run about 5.9 s (`run_sweep`: `length = before + after` with `before = plan.ir_before`). P45.2 and the
  comment in `fra.cpp` give the scatter of $\hat v$, +2.0/−3.7 dB for four segments; the SNR's estimate goes as
  $1/\hat v$ and scatters by +3.7/−2.0 dB. P108's 2153 Hz for the default grid's last step is 2152.4 Hz.

### What the review against the code found

A reader checked the draft of Chapters 23 and 24 against the code and the design log (read only) and recomputed every
worked number. Claims 4, 6, 8, 9, 11, 13, 17, 19 and 21 of Chapter 23 and 5 to 7 of Chapter 24 were checked again and
held; the others rest on the file and line given. Each is fixed in the chapter.

1. Wrapped phases: the engine's table and the gate give $(-180°, 180°]$, the page $[-180°, 180°)$; the chapter says
   within ±180°.
2. The pilot's search assumes 0.1 s of buffering, and the engine's `--pilot-search-s` can widen it.
3. At $\rho_\mathrm{min}$ the pilot is found in half the alignments; the chapter now says so and gives the 3 dB margin.
4. The phase slope's fraction on the interface's loop was 0.0227 frame at 192 kHz.
5. × beside the delay kept forgets it at once, on the FRA and the Sweeps page (code 79, action 2).
6. The 1 kHz point's test comes before the test for no usable point.
7. The page, not the gateway, converts the gain to V/V (`fraGainScale`).
8. The SNR uses 4 to 16 segments, never fewer than the coherence's four.
9. The scatter's signs: above.
10. The engine stores the SNR (`keep_snr`).
11. The sweep's noise span is $a + b'$: above.
12. The engine's $b'$ takes $K$ from the band played at both ends.
13. $w + p$ is 92.1 ms for the default sweep.
14. The external trigger's noise is the frames before those recorded.
15. The perfect path is gated with its phase origin at the peak.
16. A crossing is missed only by the stepped sine's short-way steps; the impulse methods' unwrapped phase keeps it.
17. The notch half way between 886 Hz and 1129 Hz needs the grid without the 1 kHz point that Normalize adds.
18. 2152 Hz: above.
19. The refinement's biquad is times 0.5.
20. The automatic level's third rule tests the next drive's change.
21. $(2/\pi)\arcsin(1/1.122) = 0.7003$.
22. The Start level is shown through the first output's factor, and the ceilings stay in dBFS.
23. Chapter 24: 6 to 11 passes at each response's own orders (Table 275); the second start also runs when a fit
    cannot be judged, for at least two poles; uniform weights make the 20 Hz corner's error nine times larger; a right
    model fails once in about 390 to 555 fits; the climb's third outcome, "No good fit before the points ran out"; the
    analog loop's fit with the delay left out and the poles free; response D without the 1 kHz point; the
    right-half-plane poles from 40 to 131 kHz; and the dashed fits outside their band, a default. The loop's
    $\chi^2_\nu$ and $T$ are given to the design log's 0.13 and −5.32 µs.

## Chapter 24, the curve fit of poles and zeros

### Sections

| Manual section | Design log | Interface note | Code |
|---|---|---|---|
| `sec:curve-fit`, the chapter | P34 (superseded), P111 | I13.8 | `gateway/src/pz_fit.h`, `pz_fit.cpp`, `frontend/web/fra_fit.js` |
| `sec:fit-model`, the model | P111.1 (Table 274), P111.2 (Eq. 449), P113.1, P118.6 | I13.8 | `pz_fit.cpp` (`eval_pz`, `pz_synth`, `gain_of`, `clean_conj`) |
| `sec:fit-linear`, the linear fit | P111.2 (Eqs. 450 to 453), P111.3 (Tables 275 and 276, Figures 350 and 351), P111.15 | I13.8 | `pz_fit.cpp` (`pz_linear_fit`, `arnoldi`, `basis_roots`, `pz_eigenvalues`) |
| `sec:fit-ml`, the refinement by maximum likelihood | P111.2 (Eq. 454), P111.3 (Table 276), P111.15 (Eqs. 465 and 466) | I13.8 | `pz_fit.cpp` (`refine`, `refine_residual`, `refine_jacobian`, `second_start`, `peak_start`), `gateway/src/lsq_trf.h` |
| `sec:fit-order`, the order and each point's noise | P111.4 and P111.5 (Eqs. 455 to 459, Tables 277 to 280, Figure 352), P111.16, P118.1, P118.2, P120.1 (Figure 369) | I13.8 | `pz_fit.cpp` (`pz_fit`, `score_of`, `cancel_pairs`, `fit_once`) |
| `sec:fit-delay`, the delay and stable poles | P111.6 (Eq. 460, Table 281), P118.3 to P118.6 (Eqs. 474 and 475, Tables 299 and 300), P120 (Eq. 476, Table 302) | I13.8 | `pz_fit.cpp` (`delay_starts`, the flip of unstable poles, the bounds) |
| `sec:fit-tables`, the tables, the synthesis and the time response | P111.7 (Eqs. 461 to 464), P113, P114 (Eq. 470), P115, P116, P117 (Eqs. 472 and 473), P121, P146.6, P180.4 | I13.8, I13.9, I13.15 | `fra_fit.js` (`residues`, `synth`, `addOwn`), `frontend/web/fra_export.js`, `pz_fit.cpp` (`pz_time_response`, `pz_expm`, `pz_step_metrics`) |

### Equations

| Manual label | Design log | Manual label | Design log |
|---|---|---|---|
| `eq:fit-model` | Eq. 449 | `eq:fit-test-hp` | Eq. 457 |
| `eq:fit-rad` | — (P113.1) | `eq:fit-delay-start` | Eq. 460 |
| `eq:fit-gain` | — (`gain_of`; P118.6) | `eq:fit-mirror` | Eq. 474 |
| `eq:fit-levy` | Eq. 450 | `eq:fit-causal` | Eq. 475 |
| `eq:fit-sk` | Eq. 451 | `eq:fit-flip` | Eq. 476 |
| `eq:fit-arnoldi` | Eq. 452 | `eq:fit-residue` | Eq. 461 |
| `eq:fit-roots` | Eq. 453 | `eq:fit-poly` | Eq. 462 (both polynomials monic) |
| `eq:fit-ml` | Eq. 454 | `eq:fit-scale` | Eq. 463 |
| `eq:fit-chi2` | Eq. 455 (with the delay's parameter, as the code counts) | `eq:fit-delete` | Eq. 464 |
| `eq:fit-jacobian` | Eq. 465 | `eq:fit-delete-in` | Eq. 472 |
| `eq:fit-dlog` | Eq. 466 | `eq:fit-doublet` | Eq. 473 |
| `eq:fit-noise` | Eq. 459 | `eq:fit-snr-ratio` | Eq. 470 |
| `eq:fit-test` | Eq. 456 | `eq:fit-time` | — (`pz_time_response`) |

### Figures and tables

| Manual label | Design log | File |
|---|---|---|
| `fig:fit-cond` | Figure 350 (P111.3) | `../framework/figures/framework_pzfit_cond.png` |
| `fig:fit-climb` | Figure 352 (P111.5) | `../framework/figures/framework_pzfit_climb.png` |
| `fig:fit-floor` | Figure 369 (P120.1) | `../framework/figures/framework_pzfit_auto_loopback.png` |
| `tbl:fit-delay` | Table 281 (P111.6) | — |
| `tbl:fit-responses` | — (P111.3, `pz_fit_candidates.py`) | — |
| `tbl:fit-starts` | Table 302 (P120.2) | — |

### Where the manual departs from the design log

- **The frequency scale.** The design log writes $f_\mathrm{s}$ for the scale of Eq. 450; the manual writes
  $f_\mathrm{g}$, keeping $f_s$ for the sample rate, and the caption of [@fig:fit-cond] says so of its legend. P111.2
  and P118.6 call it the geometric mean of the band's ends; `pz_fit.cpp` takes the lowest and highest points fitted,
  which the manual follows.
- **The count of parameters.** Eq. 455 has $1 + P + Z$; the code counts the free roots only and adds the delay when it
  is fitted, as [@eq:fit-chi2] does.
- **The weights of HP's test.** P111.4 reads Eq. 457 with $W_m = 1/\sigma_m^2$; the code uses the fit's own weights,
  uniform or relative when chosen, as the manual says.
- **Code that the notes do not describe.** The median noise of a point without an SNR, the root dropped when a leading
  coefficient falls below $10^{-10}$ of the coefficients' norm, the monic polynomial form, and the time response of a
  fit (`pz_time_response`, which neither P111 nor I13.8 describes) come from the code.
- **The Delay bubble is stale.** The dialog's Delay bubble and the head comment of `pz_fit.h` say that the fitted delay
  starts from the phase's slope over the top octave; the program uses three starts (P120.2, I13.8, `delay_starts`),
  as the manual says.
- **Coinciding roots.** The page's pole-residue form refuses poles within $10^{-9}$ of their modulus, and the
  gateway's time response takes the state-space path within $10^{-6}$; the manual gives each where it applies.
- **A deleted root.** P117's options O1 to O5 have no recorded decision; the program corrects the gain for a root more
  than 10 times above the band's top and greys the roots far outside the region, as the manual describes.
- **Superseded text.** P34's Eqs. 107 to 112 and its plan; P111.9's Synthesize button; P111.12, P111.14 and P118's
  floor of 0 and the delay's default "none" (now 0.003 and Fitted, P120); P111.14's deletion far from the band (built:
  far above it); P113.2's 17 digits; P113.8's complex 1 kHz divisor in the scripts (P115, P116); P114.1's statement
  that the 1k Norm does not enter the fit (P115.2); the first way of the second start (P111.15); and the Python
  study's 400 evaluations (the build makes at most 100). The manual describes the program as built.
- **A locator that differs.** The design log cites Richardson and Formenti at Eqs. (16) to (22), pp. 8 and 9, and
  `pz_fit.h` at Figs. 12 to 14 and Eqs. (16) to (18), pp. 7 and 8, of the same copy; the manual cites the paper
  without a locator.

## Chapter 25, room acoustics and speech intelligibility

### Sections

| Manual section | Design log | Interface note | Code |
|---|---|---|---|
| `sec:room-sti`, the chapter | P47, P106, P109, P122, P125 | I13.4, I13.6, I13.10 | `gateway/src/room_acoustics.cpp`, `sti.cpp`, `sti_levels.cpp`, `decay_views.cpp` |
| `sec:room-params`, the room parameters | P47 (Eqs. 174 to 177, Table 91), P109 (Eq. 445, Table 263) | I13.4 | `room_acoustics.cpp` (`room_acoustics`, `octave_sos`, `lundeby`, `room_band`, `decay_time`) |
| `sec:room-scatter`, how far one measurement can be trusted | P47 (Eqs. 233 to 236, Tables 110 and 111, Figure 154) | — | `scripts_archive/room_acoustics_stats.cpp`, `room_tolerance_numbers.py`; `gateway/checks/room_acoustics_check.cpp` |
| `sec:decay-views`, decay views | P122 (Eqs. 479 to 486, Tables 304 to 306, Figure 374) | I13.10 | `decay_views.cpp`, `frontend/web/fra_decay.js` |
| `sec:sti`, the speech transmission index | P106 (Eqs. 433 to 439, Tables 248 to 253, Figure 325), P109 (Tables 261 and 262, Figure 337), P125 (Eqs. 489 to 491, Tables 311 and 312) | I13.6 | `sti.cpp`, `sti.h`, `sti_levels.cpp`, `engine/src/generator.cpp` (`gen_add_sti_speech_noise`) |

### Equations

| Manual label | Design log | Manual label | Design log |
|---|---|---|---|
| `eq:room-octave` | Eq. 174 | `eq:decay-width` | Eq. 484 |
| `eq:room-backward` | Eq. 445 | `eq:decay-period` | Eq. 485 |
| `eq:room-end-test` | — (P47, Lundeby's step 3; `lundeby`) | `eq:decay-rate` | Eq. 486 |
| `eq:room-tail` | Eq. 175 | `eq:sti-mod` | — (P106.1; `sti_mod_hz`) |
| `eq:room-schroeder` | Eq. 176 | `eq:sti-mtf` | Eq. 433 |
| `eq:room-t60` | — (P47; `decay_time`) | `eq:sti-mtf-decay` | — (P106.7's closed form, derived here) |
| `eq:room-clarity` | Eq. 177 | `eq:sti-filter` | Eq. 437 |
| `eq:room-scatter` | Eq. 233 | `eq:sti-noise` | Eq. 434 |
| `eq:room-jensen` | Eq. 234 | `eq:sti-hearing` | Eq. 435 |
| `eq:room-bias` | Eq. 235 | `eq:sti-masking` | — (Table A.2; `sti_masking_slope_db`) |
| `eq:room-tolerance` | Eq. 236 | `eq:sti-ti` | Eq. 436, its first line |
| `eq:decay-tone` | Eq. 479 | `eq:sti-index` | Eq. 436, its second line |
| `eq:decay-window` | Eq. 481 | `eq:sti-level` | — (P106.10; `StiBandMeter`) |
| `eq:decay-csd` | Eq. 480 | `eq:sti-testnoise` | Eq. 438 |
| `eq:decay-parseval` | Eq. 482 | `eq:sti-noise-spread` | Eq. 439 |
| `eq:decay-burst` | Eq. 483 | `eq:sti-level-scatter` | Eq. 489 |
| | | `eq:sti-snr-scatter` | Eq. 490 |
| | | `eq:sti-index-scatter` | Eq. 491 |

### Figures and tables

| Manual label | Design log | File |
|---|---|---|
| `fig:room-stats` | Figure 154 (P47) | `../framework/figures/framework_room_stats.png` |
| `fig:decay-example` | Figure 374 (P122.1) | `../framework/figures/framework_decay_example.png` |
| `fig:sti-built` | Figure 325 (P106.10) | `../framework/figures/framework_sti_built.png` |
| `fig:sti-calibration` | Figure 313 (P106.4) | `../framework/figures/framework_sti_calibration.png` |
| `fig:sti-cross` | Figure 337 (P109) | `../framework/figures/framework_sti_cross_diff.png` |
| `tbl:room-gates` | — (P47; `room_band`) | — |
| `tbl:room-scatter` | Table 110 (P47), the bias over ISO's range only | — |
| `tbl:decay-cases` | Table 305, P122.7 and P122.8 | — |
| `tbl:sti-constants` | Tables A.1, A.3 and A.4 as A-21 prints them (`kStiAlpha`, `kStiBeta`, `kStiThresholdDb`, `kStiSpeechDb`) | — |
| `tbl:sti-needs` | Table 248 (P106.1) | — |
| `tbl:sti-level-scatter` | Table 311 (P125.3) | — |

### The sources

- **Read again for the manual.** A-21's page, its Steps 1 to 18 and Tables A.1 to A.4, which agree with the constants
  of `sti.cpp`; REW's help pages Waterfall Graph and Spectral Decay Graph (`help_en-GB`); ARTA's manual, §6.5,
  pp. 118 and 119, rendered and read. `ch25_numbers.py` recomputes every number the chapter substitutes (145 checks,
  none off).
- **Not read.** ISO 3382-1, ISO 3382-2, IEC 61260-1 and IEC 60268-16, as the design log says of each: the chapter
  cites them for what the design log and the code take from them, through A-21, pyrato and MATLAB. Schroeder (1965)
  and Lundeby and others (1995) are cited for their methods without a locator; the steps of Lundeby's iteration are
  the program's, which follow pyrato's implementation with other settings, as `room_acoustics.cpp` records.
  pyrato and MATLAB's `speechTransmissionIndex.m` are cited as the code's comments cite them.

### Where the manual departs from the design log

- **The resolution of a decay view.** REW's help says only that the overall width, left side plus right side, sets
  each slice's resolution; $1/(T_r + T_w)$ is the program's reading of it, which P122 attributes to REW.
- **The cap at 1.** `sti_index` caps the STI at 1, since a weak octave between strong ones can lift the sum to 1.036;
  neither the design log nor I13.6 says so, and the manual gives it from the code.
- **The noise taken from the speech.** The code subtracts the noise from the speech only when both are measured, and
  takes speech measured beside a noise from elsewhere as the speech alone, with a note; the manual says so, as I13.6
  says "with both measured".
- **What the checks are.** P47's Eq. 232, the normal values of the check's synthetic rooms, and Table 111, the checks'
  tolerances before and after, document the program's own checks and stay in the design log; Eq. 236 appears as the
  error a mean over $N$ positions can be expected to keep.
- **Two values rounded otherwise.** P125.4's text gives the factor $\sqrt{g^2 + (g - 1)^2}$ at 3 dB as 2.243 and the
  bound for 10 dB over 1 s as 0.004, where its Table 312 has 2.242 and 0.0035; the manual gives 2.2425 and 0.0035, as
  `ch25_numbers.py` computes them.
- **A-21's cross-references.** A-21's Step 9 refers to Table A.3 for the masking slope and its Step 12 to Table A.2
  for the threshold; the formulas and values are those of Table A.2 and Table A.3, as the manual names them. A-21
  prints 6.3 Hz as 5.3 Hz among the modulation frequencies; the program takes the exact $10^{n/10}$ Hz.

### What the review against the code found

A read-only review compared every statement about the program with the code; about 120 held, and each finding below
was checked again in the code before it was acted on.

- **Corrected: the external trigger's band.** The draft said an external trigger states no band, so 20 Hz to
  $0.45 f_s$ is taken. `fra_run.cpp` refuses an external-trigger run without Start and Stop and stores both, so every
  method's band is its Start to Stop; the fallback applies only to an impulse without a valid band.
- **Corrected: a record that has not reached the noise.** The draft said the end-of-record test leaves the record
  whole. It only clears `reached`: the truncation and the tail stay as found ("Only a note", the code's comment). Only
  a crossing past the record's end, or before its start, leaves the record whole, with the tail taken from the line at
  the record's end; the chapter now gives the cases.
- **Corrected: the decay views' levels.** The draft said every quantity of the chapter is free of the response's gain;
  the decay views give levels in dB of it, a unit impulse reading 0 dB.
- **Added: Lundeby's other stops.** The first fit with fewer than three blocks or a line that does not fall stops the
  iteration with the record whole and no tail; the passes also stop, keeping the last crossing, with fewer than four
  blocks or a late fit of fewer than three blocks or one that does not fall. $B T_h$ is held at 1 or more, so the
  end-of-record bound is at most 18.4 dB.
- **Added: the STI's octaves without an INR.** Only octaves that the room parameters analysed, wholly inside the band,
  carry an INR; at rates up to 24 933 Hz the 8 kHz octave is always partly outside the band.
- **Corrected: the levels' refusals.** Speech less than 0.1 dB above the noise in any octave refuses the levels as a
  whole, the note naming the first such octave, and the panel reads "STI not given"; any mixture of units is refused,
  not only a measured level beside a typed one; the note on measured speech applies whenever the noise is not
  measured; a recording's levels go through the response input's calibration, with their note.
- **Corrected: three quotations.** "partly outside the band measured (octave … to … Hz)", the full note on levels in
  dB re full scale, and the panel's own "masking and the threshold left out" are quoted as the code writes them, and
  the STI's "No STI" messages for the analysed part are added.
- **Corrected: the test noise's band.** The draft said the row's band must hold the seven octaves; nothing enforces
  it: an octave partly inside gets its whole Table A.4 power on its bins there, and one outside stays silent.
- **Corrected: the test noise's scatter.** The draft gave 0.031 dB (Eq. 439) and 0.0096 dB (P125.3's simulation)
  for the same quantity without saying why; Eq. 439 treats the leftover part of a period as random noise and
  overstates it, which the chapter now says, with the random noise's 0.146 dB beside the filter's 0.141 dB.
- **Corrected: the decay views' equations.** The sliding window's and the CSD's windows are now written with the
  delay counted from the peak $t_0$, as the text and `decay_views.cpp` count it; the CSD's width is
  $T_r + T_w - \tau$; Parseval's relation holds exactly only for a rectangular left edge and a right end past the
  response, which the program's Hann and Tukey sides make approximate.
- **Made explicit: the zeros' energy.** The STI keeps the energy in the zeros at its own times, the room parameters
  add it to the start's sample.
- **Not changed: runtime results.** The scatter table's EDT and $T_{20}$ columns, the bias constant and the checks'
  and MATLAB's results are the design log's measurements, which reading code cannot check; the $T_{30}$ columns and
  the clarity bounds agree with `room_acoustics_check.cpp`.

### Program text and behaviour found while writing, for the user to decide

- **Fixed: the external trigger's band.** `room_acoustics.cpp` (the band's comment) and `sti.cpp` (likewise) said that
  an external trigger states no band, and I13.4 said the band defaults to 20 Hz to $0.45 f_s$ "as for external
  trigger", while the engine refuses an external-trigger run without Start and Stop and passes both on. All three now
  say that every run states its band, an external trigger's too, and that the default serves a response that states
  none.
- **Fixed: Lundeby's fits.** `room_acoustics.cpp`'s comments said the first fit ends at the first block within 10 dB of
  the noise and the late fit at the first within 5 dB. They now say that each fit stops at the block before that one,
  since `fit` leaves out its end index, as the chapter says.
- **Fixed (ui_audit.md, GEN-26): a misleading refusal.** A speech-spectrum noise row whose band holds none of the seven
  octaves was refused with "no room for another source" (`gen_commands.cpp`, after `gen_add_sti_speech_noise` returned
  $-1$), which named the wrong cause, and so was a row of any spectrum whose band holds no bin of the period. The two
  are now refused with "band holds no bin in the STI octaves, 89.1 Hz to 11.22 kHz" and "band holds no bin of the
  period" (P106.9; I5, code 40).
- **Not a problem (the user, 2026-12-29): the cap at 1.** `sti_index` caps the STI at 1, which neither the design log
  nor I13.6 states; the code's comment states the cap and its sources, which the user found enough. Left as it is.

### What the review against the notes and the sources found

A second read-only review checked every number, derivation, table cell and citation against the design log, the
interfaces note, A-21's page, REW's two help pages and ARTA's pages 118 and 119; about 220 numbers, 32 of 33
derivation steps, every cell of the six tables and 34 of 39 citations held. Each finding was checked again before it
was acted on.

- **Corrected: the STI's bound.** The draft said the STI moves by at most $\alpha_k$ per unit of $\mathrm{MTI}_k$
  "since the redundancy terms subtract", which bounds the derivative from above only. Its magnitude passes $\alpha_k$
  when an octave's MTI lies below its neighbours' by $(4\alpha_k/(\beta_{k-1} + \beta_k))^2$, 9.7 at 250 Hz and 16 to
  454 elsewhere; the chapter now gives the derivative and the condition, as P125.4 does not.
- **Corrected: the bias's cause.** The range set on the measured curve explains most of the bias, not all of it: the
  fixed range's $c = 0.42$ still lies about $0.2/(BT)$ above Jensen's term, a remainder P47 has not traced.
- **Corrected: attributions.** ISO 3382-2 is cited for $B T \ge 4$ only, the choice of $T_{20}$ or EDT being the
  program's; the modulation transfer is cited to A-21's Step 3 without Schroeder's name, which A-21 does not give;
  REW's help finds the CSD "often more useful" for drive units, whose later response can be noisy; the table's
  caption ties only the 100 ms rise time to room resonances; the calibration offsets of A-21 are MATLAB's results,
  against its 0.3120; and the response alone of A-21, 0.3541, and its STI with the levels, 0.3115, are the program's.
- **Removed: REW's import.** The sentence that REW imports no decay data but computes its views from the program's
  WAV cited the CSD page, which says nothing of importing, and stated as fact what P122.7 records as not tried.
- **Corrected: wording.** The tolerance's chance is at most $6.3 \times 10^{-5}$ for a Gaussian scatter; the
  clarity values' bounds are the broadband tolerances, without "in proportion"; the sliding window's right side is
  flat to three quarters of $T_w$; the default speech level is at the listener, the level A-21 sets at 1 m from the
  talker; the test noise's 0.0096 dB is a simulation of random-phase lines from 60 to 260 Hz; the attenuations are
  given at twice the centre and at the next base-10 centre; the example figure's window is 100 ms and 400 ms; and
  $27.288/20 = 1.3644$.
- **Confirmed: the fixes of the first review,** which reached the text while this review read it.
