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
