# HP's dynamic signal analysers, 3561A to 35670A: features and specifications from their documentation (read 2026-12-08)

Research record behind the analysers' column in the feature matrix (framework plan, Section 20, Figure 17) and the
hardware comparison of Section 25. Two readers each took one generation: the 35660A, 35665A and 35670A, and the 3561A,
3562A and 3563A. Every number was read on pages rendered from the PDFs with PyMuPDF at 160 dpi; text extraction was
used only to find pages. Three pages were checked again by eye for this record: the 35670A data sheet p. 4, the
35670A service guide pp. 1-5 and 1-6, and the 3562A brochure p. 17.

The documents are third-party copies and are not part of the repository. Each is listed with its URL (a Wayback
capture where that is where it came from) and the first 12 hexadecimal digits of its SHA-256, so that it can be
fetched again and checked.

Citation form: a document code, the PDF page (counted from 1) and the printed page, for example "OG PDF 105 / p.4-7".
Where the printed page equals the PDF page, one number is given.

Marks: Y the documentation says the analyser can; P partly, only with an option, or only indirectly; N not found in
the sections read (listed under each part).

## Part 1. The 35660A, 35665A and 35670A (1988 to 2018)

### 1.1 Documents

| Code | Title, part number, edition | Source | SHA-256 | Pages |
|---|---|---|---|---|
| DS15 | Keysight 35670A Data Sheet, 5966-3064E, 21 May 2015 | http://web.archive.org/web/20150824114127id_/http://literature.cdn.keysight.com:80/litweb/pdf/5966-3064E.pdf | 4ef57cfa76f9 | 10 |
| DS17 | The same data sheet, 5966-3064E, 1 Dec 2017 (cover, p. 2 and date line read) | http://web.archive.org/web/20201023104841id_/https://www.keysight.com/us/en/assets/7018-06687/data-sheets/5966-3064.pdf | 262cc5383e1c | 10 |
| TO | Keysight 35670A Technical Overview, 5966-3063E, 2 Dec 2017 | https://assets.testequity.com/te1/Documents/pdf/keysight/Keysight_5966-3063_Technical_Overview_1025.pdf (a distributor's copy) | d844f0326c18 | 19 |
| OG | Agilent 35670A Operator's Guide, 35670-90053, Oct 2000, firmware A.00.00 | https://xdevs.com/doc/HP_Agilent_Keysight/HP%2035670A%20Operator.pdf | c6bb32515b26 | 368 |
| QS | Agilent 35670A Quick Start Guide, 35670-90056, Oct 2000 | https://xdevs.com/doc/HP_Agilent_Keysight/HP%2035670A%20Quick%20Start%20Guide.pdf | ca5514795085 | 92 |
| GP | GPIB Programming with the Agilent 35670A, 35670-90057, Dec 2000 (© 1991–2000) | https://xdevs.com/doc/HP_Agilent_Keysight/HP%2035670A%20GPIB%20Programming.pdf | 9e3c5ee579ad | 796 |
| SG10 | Agilent 35670A Service Guide, 35670-90066, March 2010 (updates the general specifications, p. 1-13) | https://xdevs.com/doc/HP/35670A.pdf (also archive.org item hp_35670A) | 0dc4dc3ffab5 | 439 |
| SG01 | The same service guide, March 2001 (edition history only) | https://xdevs.com/doc/HP_Agilent_Keysight/HP%2035670A%20Service.pdf | 2aad9315a17a | 439 |
| SUP | Agilent 35670A Supplement to Installation, Service and Operator's Guide, 35670-90067, 3rd ed., Aug 2006 | https://archive.org/download/manualzilla-id-7330430/7330430.pdf | c987d69a7aef | 52 |
| A65 | Agilent 35665A 2-Channel DC to 102.4 kHz Dynamic Signal Analyzer, data sheet (no literature number, 2001) | https://atecorp.com/getmedia/2c58c4f7-6a9f-4cee-a1fc-236414997993/hp-agilent-35665a_datasheet_1.pdf (a rental company's copy) | 7d435a225d66 | 5 |
| OG65 | HP 35665A Operator's Guide, 35665-90026, Sept 1991 (title and contents) | https://archive.org/download/hp_35665A_UM/35665A_UM.pdf | 79207e4a8f6f | 144 |
| CG65 | HP 35665A Concepts Guide, 35665-90028, Sept 1991 (title page) | https://archive.org/download/hp_35665A_CG/35665A_CG.pdf | 9f3f47a7279b | 235 |
| PR65 | HP-IB Programming with the HP 35665A, 35665-90056, June 1995 (title page) | https://archive.org/download/manualsonline-id-094527ea-4e2f-4c3f-9cd0-aabbdae561a0/094527ea-4e2f-4c3f-9cd0-aabbdae561a0.pdf | 2d1c3543bf39 | 684 |
| GS60 | HP 35660A Getting Started Guide, 35660-90005, July 1988 (contents) | https://archive.org/download/hp_35660a_um/35660a_um.pdf | d982aa5cdf6e | 152 |
| SM60 | HP 35660A Service Manual, 35660-90050, Oct 1988 (contents) | https://archive.org/download/hp_35660A_sm/35660A_sm.pdf | 598163bc394b | 205 |
| PR60 | HP 35660A HP-IB Programming Reference, 35660-90025, July 1988 (title pages) | https://archive.org/download/manualsonline-id-00ef3a68-db66-45d3-b040-0aa31ad6cad2/00ef3a68-db66-45d3-b040-0aa31ad6cad2.pdf | c8f827886c4e | 432 |
| C89, C90, C91, C92, C93, C00 | HP catalogues 1989 to 1993 and the Agilent catalogue 2000 | https://hparchive.com/Catalogs/HP-Catalog-YYYY.pdf and Agilent-Catalog-2000.pdf | a1d1142f8c09, 9e38a8ad08f2, ed3988d31fb5, 76c45a86a939, ebbc3f32aa46, 7bf80937c7cb | 799, 767, 704, 732, 660, 608 |

Keysight's product pages for the three models were read on 2026-12-08 through a web reader, not rendered:
https://www.keysight.com/us/en/product/35670A/fft-dynamic-signal-analyzer-dc1024-khz.html,
https://www.keysight.com/us/en/product/35665A/dynamic-signal-analyzer.html and
https://www.keysight.com/us/en/product/35660A/2channel-dynamic-signal-analyzer.html.

Not found: the 35670A Installation and Verification Guide (35670-90054; the service guide's chapters 2 and 3 cover
it); the 35665A Technical Data 5091-4805E and 5091-2492E (named in the 1999 catalogue; no Wayback capture). Keysight's
asset URLs return a bot check to plain downloads.

### 1.2 Feature marks (best model, normally the 35670A)

Sections read for the N marks: DS15 and TO in full; SG10 chapter 1 (PDF 20–34) and chapter 8 (PDF 320, 324, 326); OG
contents (PDF 11–17), Part I and chapters 3–7, 9, 17 and 18 at the pages cited; GP contents, status registers, the
SOURce chapter, the error messages and appendix B-4; QS contents. OG, GP and QS were also searched for THD+N, SINAD,
intermodulation, crosstalk, maximum length or pseudo-random, multitone, jitter, counter and external clock.

| # | Feature | Mark | 35665A / 35660A | Citation and reason |
|---|---|---|---|---|
| 1 | Oscilloscope with trigger | Y | Y / Y | "Oscilloscope mode" of the time waveform (DS15 p.2); triggers free run, external, channel 1–4, source, GPIB, with pre- and post-trigger delay (OG PDF 34 / p.Part I-14); the display is the FFT time record. 35665A "audio oscilloscope" (C91 PDF 141 / p.159); 35660A internal trigger, ± slope, level ±100 % of range (C89 PDF 161 / p.156) |
| 2 | Measurements on the trace | P | — | Marker frequency and amplitude (OG PDF 103 / p.4-5); rms, peak, peak-to-peak units and a band-power marker (DS15 p.2; TO p.6); time-parameter markers (OG PDF 124 / p.5-10); no crest factor or automatic rms or peak-to-peak of the waveform |
| 3 | Averaged FFT spectrum | Y | Y / Y | RMS, RMS exponential, time, time exponential, peak hold, 1 to 9 999 999 averages, overlap, preview, overload reject (DS15 pp.2–3; OG PDF 36). 35660A: RMS, RMS exponential, vector, vector exponential, peak hold (C89 PDF 159 / p.154) |
| 4 | Fractional-octave bands | Y (option 1D1) | Y (1D1) / N | 1/1, 1/3, 1/12 octave to ANSI S1.11-1986 Order 3 Type 1-D; real-time 1/3 octave to 40, 20 and 10 kHz on 1, 2 and 4 channels (DS15 p.8; SG10 PDF 34 / p.1-16) |
| 5 | Zoom FFT | Y | Y / Y | Zoom to 244 µHz resolution anywhere up to 102.4 kHz (DS15 p.3); digital local oscillator and decimating filter (SG10 PDF 324 / p.8-22); source band-translated (TO p.7); 35660A digital zoom (C89 PDF 158 / p.153) |
| 6 | Spectrogram or waterfall | Y | Y / — | Waterfall with ±45° skew, markers and slices (DS15 p.2; OG PDF 181 / p.9-7); 1 to 32 767 traces (GP PDF 236 / p.6-128); a line waterfall, not a colour spectrogram |
| 7 | Frequency counter | P | — | Marker frequency at bin resolution only (OG PDF 103 / p.4-5: a 10.000 kHz crystal reads 9.984 kHz at full span, 10.002 kHz at 400 Hz span); the tachometer shows RPM, ±100 ppm typical (TO p.3; DS15 p.7) |
| 8 | True-RMS voltmeter | P | — | No voltmeter mode; band-limited rms from the band-power marker (TO p.6) or the octave overall band (OG PDF 94 / p.3-8) |
| 9 | Sound level meter | Y (1D1, microphone power UK4) | Y (1D1) / N | Fast 125 ms, slow 1 s, Leq, impulse, peak hold (OG PDF 93–95 / pp.3-7 to 3-9), to IEC 651-1979 Type 0 Impulse (TO p.11); analog A-weighting Type 0 (SG10 PDF 26 / p.1-8); B and C weighting only as math on spectra (DS15 p.3; OG PDF 345 / p.18-3) |
| 10 | Waveforms and noise | Y | Y / Y (fewer) | Sine 0–115 kHz in 15.625 mHz steps, Gaussian random, burst random, periodic chirp, burst chirp, pink, user or captured with 1D4 (GP PDF 535–537 / pp.19-3 to 19-5); ±10 V dc offset (DS15 p.7). 35660A: random, periodic chirp, fixed sine (C89 PDF 161 / p.156) |
| 11 | Sweeps | Y (1D2) | Y (1D2) / N | Swept sine, linear or log, up or down, automatic or manual (TO p.12; OG PDF 110–111 / pp.4-12, 4-13); periodic chirp (GP p.19-5) |
| 12 | Multitone, periodic noise | P | — | Periodic chirp only; a user multitone as a repeated arbitrary record with 1D4 (OG PDF 138 / p.6-2) |
| 13 | Maximum-length sequence | N | N / N | Not among the source types (GP p.19-5) |
| 14 | Arbitrary waveform | Y (1D4) | Y (1D4) / N | One time record (2.56 × lines points) at the measurement rate, repeated or triggered (SG10 PDF 33 / p.1-15; OG PDF 138 / p.6-2); eight stored waveforms (TO p.15) |
| 15 | Modulation and bursts | P | — | Burst random and burst chirp, 0–100 % of the record (GP PDF 534 / p.19-2); no AM, FM or PM source |
| 16 | Tone locked to an FFT bin | P (inference) | — | Sine in 15.625 mHz steps (GP p.19-3) from the clock that drives the ADC (SG10 PDF 326 / p.8-24); no lock-to-bin function documented |
| 17 | Dither, J-test, jitter signal | N | N / N | Not among the source types |
| 18 | THD and harmonic levels | Y | — / harmonic markers | Harmonic markers with a THD readout in % (OG PDF 105 / p.4-7) and a data table (TO p.6); the analyser's own harmonics below −80 dBfs (DS15 p.5) |
| 19 | THD+N | N | — | Not found; HP gave SINAD and S/N only for the 8903B audio analyser (C00 PDF 222) |
| 20 | SNR, SINAD, ENOB, noise | P | — | Noise density in V²/Hz or V/√Hz (OG PDF 104 / p.4-6); S/N from coherence by math (OG PDF 354 / p.18-12) |
| 21 | Dynamic range at −60 dBFS | N | — | Not found |
| 22 | IMD, SMPTE and DIN | P (inference) | — | The sideband-power marker sums sidebands at a set spacing (OG PDF 106 / p.4-8); no IMD readout; two tones need 1D4 or an external generator |
| 23 | IMD, CCIF, DFD, MD | P (inference) | — | Difference tone by relative marker only; marked N in the matrix, as for the 3562A (Part 3) |
| 24 | Dynamic IM | N | — | Not found |
| 25 | Multitone TD+N | N | — | Not found |
| 26 | Distortion against frequency, stepped | N | — | Swept sine measures the fundamental only |
| 27 | Harmonics from a sweep | P (1D0, inference) | — | Computed order tracking follows up to 5 orders of a swept tachometer frequency (TO pp.9–10); limits (max order × max RPM)/60 ≤ 25.6 kHz, ramp 750–1000 RPM/s (DS15 p.8; SG10 PDF 32 / p.1-14) |
| 28 | Distortion against level | N | — | Not found |
| 29 | Crosstalk | P | — | Two-channel response between driven and undriven channels (OG PDF 108 / p.4-10) |
| 30 | Log-sweep impulse response | N | — | Not found; FFT⁻¹ of a measured response is possible (DS15 p.3) |
| 31 | Reference channel, coherence | Y | Y / Y | Responses 2/1, 3/1, 4/1, 4/3, coherence, cross spectrum (OG PDF 24); channel 1, or 1 and 3, as reference with AY6 (TO pp.7, 14) |
| 32 | Stepped-sine response | Y (1D2) | Y (1D2) / N | Settle and integrate time, auto-resolution, auto-level, autorange; 130 dB dynamic range (OG PDF 111 / p.4-13; C93 PDF 219; SG10 PDF 33 / p.1-15) |
| 33 | Noise or periodic-noise response | Y | Y / Y | Periodic chirp, random, burst or pink stimulus (OG PDF 108 / p.4-10) |
| 34 | MLS response | N | — | Not found |
| 35 | Windows, phase, group delay | Y | Y / Y | Hann, flat top, uniform, force, exponential (DS15 pp.3, 5); phase, unwrapped phase, Nyquist, polar, Bode (DS15 p.2); group delay with aperture (OG PDF 112 / p.4-14) |
| 36 | Fractional-octave smoothing | N | — | Not found |
| 37 | Decay views | P | — | Time-stepped waterfall of spectra or octave bands (TO pp.5, 11); no cumulative spectral decay |
| 38 | Clock-drift correction | N | — | Not found; source and ADC share one clock (SG10 p.8-24) |
| 39 | Loopback calibration | P | — | Self-calibration of the inputs (DS15 p.3; specifications within 2 h of it, DS15 p.4); the source response cancels in a two-channel ratio. Marked P in the matrix |
| 40 | Impedance with a reference resistor | P | — | By a two-channel response and user math (DS15 p.3); no impedance mode |
| 41 | Component values | P (Q only) | — | Frequency-and-damping marker (TO p.7); Q and 3 dB bandwidth "can be derived using HP Instrument BASIC" (C93 PDF 216) |
| 42 | Thiele-Small parameters | N | — | Not found |
| 43 | Microphone and SPL calibration | Y | — | Sensitivity entered or calibrated, readings in dBSPL re 20 µPa (OG PDF 90 / p.3-4; QS p.34, 1D1); UK4 microphone adapter (C93 PDF 218) |
| 44 | Room parameters | N | — | Not found |
| 45 | STI | N | — | Not found |
| 46 | Equaliser design | P in the control-loop sense | — | Compensation modelled by curve fit (C93 PDF 219); marked N in the matrix, since it is not audio equaliser design |
| 47 | Directivity and polar plots | N | — | The polar display is a complex-plane plot (DS15 p.2) |
| 48 | Calibration in volts | Y | — | dBVrms, V, V², V²/Hz, dBm, engineering units (DS15 p.2); absolute accuracy specified (DS15 p.4) |
| 49 | Recording, offline analysis | Y | — | Time capture over 6 MSamples in 16 MB (DS15 p.2; TO p.15), saved to disk or GPIB, analysed in FFT, octave, order, histogram and correlation modes (DS15 p.3); to RAM, not streamed. 35665A: 200 kSamples, 1.2 M with 1C1, 3.2 M with ANA (C93 PDF 216) |
| 50 | Export and import | Y | — | ASCII or SDF on MS-DOS or LIF disks (DS15 p.3); HP-GL to file (TO p.9); 401-point trace in under 45 ms over GPIB (DS15 p.7) |
| 51 | Automation interface | Y | — | GPIB, IEEE 488.1/488.2, SCPI 1992 (DS15 p.7); Instrument BASIC (1C2) (TO p.13); on the 35660A as the separate HP 35680A (C89 PDF 160) |
| 52 | Simulated input | P | — | A recalled capture measured in place of live input (GP p.19-5) |
| 53 | Uncertainty estimates | P | — | Normalized variance in swept sine (OG PDF 25; GP PDF 68); averaging to a set confidence in octave mode (OG PDF 93; GP p.18-2) |
| 54 | Pulse-height spectrum | N in the matrix | — | Histogram, PDF and CDF of samples, 4–1024 bins (DS15 p.2; GP PDF 676 / p.B-4): a sample histogram, not pulse heights; it has its own new row |
| 55 | Reports lost input buffers | Y | — | "Fell out of real time data acquisition." (GP PDF 705 / p.C-3); REAL-TIME annunciator (OG PDF 93); overload and half-range indicators (GP PDF 37; OG PDF 29) |
| 56 | Digital filters on the signal | P | — | Only the decimating and zoom filters (SG10 p.8-22), the analog A filter and a low-pass on the arbitrary source |
| 57 | Delay finder | Y | — | Auto- and cross-correlation (DS15 p.2; OG PDF 25); delay read with a marker |
| 58 | Long-term logging with alarms | P | — | Waterfall buffer of 32 767 traces (GP p.6-128); limit tests beep and set a register (OG PDF 339 / p.17-5) |
| 59 | Automated test runs and reports | Y (1C2) | — | Keystroke recording, programs, limit tests, plots and prints (QS p.55; OG chapter 14; TO pp.9, 13) |

### 1.3 Analyser features the matrix lacks

- Computed order tracking (1D0): order maps, order tracks of up to 5 orders per channel, RPM profiles, orbits,
  run-up and run-down plots (TO pp.9–10; DS15 p.8); tachometer input, 0.5–2048 pulses per revolution, RPM-step or
  time-step arming (DS15 p.7; C93 PDF 217).
- Swept sine refinements (1D2): auto-resolution, auto-level of the source, autorange during the sweep, settle and
  integrate time, normalized variance (C93 PDF 219; OG p.4-13).
- Curve fit and synthesis (1D3): 20 poles and 20 zeros, automatic order, weighting from coherence; pole-zero,
  pole-residue or polynomial form; editing and synthesis (TO p.14; OG chapters 15–16, PDF 303 / p.16-15).
- Histogram, PDF and CDF; auto- and cross-correlation (DS15 p.2; GP p.B-4).
- Engineering units with transducer sensitivity and ×jω, ÷jω conversion; ICP supply (TO pp.3, 6).
- Real-time octave extras: equal-confidence averaging, impulse detector, Leq, overall and A-weighted overall bands
  (OG pp.3-7 to 3-9).
- Trace math: +, −, ×, ÷, conjugate, magnitude, real, imaginary, square root, FFT, FFT⁻¹, ln, exp, ×jω, ÷jω,
  differentiation, integration, PSD, A/B/C weighting, user functions F1–F5 with constants K1–K5 (DS15 p.3); uses
  include the cepstrum, the Hilbert envelope and S/N from coherence (OG pp.18-9 to 18-12). No AM/FM/PM demodulation
  mode was found on this family.
- Special markers: harmonic and THD, sideband power, band power, frequency and damping, gain and phase margin, time
  parameters (DS15 p.2; TO pp.6–7). Data tables and limit tests with up to 800 segments (TO pp.6–7).
- Impact testing: force and exponential windows, preview and accept or reject (TO p.7).
- 12–28 V dc operation, fan-off mode for acoustics, external VGA, PC keyboard (TO pp.3–4); option 1G0 bundles a GPIB to
  USB adapter (TO p.15). The 35660A had an analysis pack of Instrument BASIC programs for distortion, filter and
  modulation tests, HP 35681A (C89 PDF 160).

### 1.4 Hardware specifications

| Item | 35670A | 35665A | 35660A |
|---|---|---|---|
| Span and channels | 102.4 kHz on 1 channel, 51.2 kHz on 2, 25.6 kHz on 4 (AY6); on AY6 the 1-channel 102.4 kHz span is not alias protected (DS15 p.4; SG10 PDF 21 / p.1-3) | 102.4 kHz (1), 51.2 kHz (2) (C93 PDF 216) | 102.4 kHz (1), 51.2 kHz (2) (C89 p.155) |
| ADC | 16 bits, a dithered two-pass 8-bit subranging converter; channels sampled together into one ADC (SG10 PDF 320 / p.8-18); full scale about 2 dB below ADC overload (DS15 p.9) | resolution 0.016 % of full scale typical (A65 p.2) | not stated |
| Sample rate | 262 144, 131 072, 65 536 Sa/s for 1, 2, 4 channels (SG10 PDF 27 / p.1-9; DS15 p.6) | 262 144 Sa/s on 1 channel (C93) | — |
| Lines | 100 to 1600; 1600 only on 1 or 2 channels (DS15 p.3; SG10 p.1-6) | 100–800 (C93) | 400 (C89 p.155) |
| Real-time bandwidth | 25.6, 12.8, 6.4 kHz on 1, 2, 4 channels, fast averaging (DS15 p.4) | 12.8 kHz fast averaging (C93 PDF 215) | 3.2 and 1.6 kHz fast averaging (C89 p.155) |
| Spurious-free dynamic range | below −80 dBfs, 90 dB typical, 50 Ω source (DS15 p.4; SG10 PDF 23 / p.1-5); harmonics, two-tone IMD and residuals each below −80 dBfs | below −72 dBfs (A65 p.2) | below −70 dB re full scale (C89 p.156) |
| FFT noise floor, typical | flat top, 64 RMS averages, 400 lines (SG10 p.1-2 states that all specifications assume 400 lines): −83, −92, −97 dB re full scale at 51.2 kHz, 6.4 kHz, 800 Hz spans on ranges above about −35 dBV; −70, −79, −88 dB on the −51 dBV range (SG10 PDF 23 / p.1-5, a plot) | below −76 dBfs (−85 typical) on +27 to −35 dBV ranges (A65 p.2) | — |
| Input noise density | below −140 dBV/√Hz above 1280 Hz, below −130 dBV/√Hz from 160 Hz to 1.28 kHz; −51 dBV range, 50 Ω, flat top, 32 averages (SG10 PDF 24 / p.1-6) | same (C93) | same, 16 averages (C89 p.156) |
| Absolute accuracy | ±2.92 % (0.25 dB) of reading ±0.025 % of full scale; ±0.15 dB at 1 kHz; flatness ±0.2 dB (DS15 p.4) | ±2.92 % ±0.025 % (C93); ±6 % in 1991 (C91 PDF 142) | ±0.5 dB ±0.03 % (C89 p.156) |
| Channel match | ±0.04 dB and ±0.5° at full scale; ±0.08 dB at −20 dBfs (SG10 PDF 25 / p.1-7) | ±0.04 dB, ±0.5° (C93) | ±0.4 dB; ±1° to 10.24 kHz (C89 p.156) |
| Input ranges | +27 dBVrms (31.7 V peak) to −51 dBVrms in 2 dB steps; maximum 42 V peak; 1 MΩ, 90 pF (SG10 PDF 26 / p.1-8; DS15 p.6 misprints µF) | same; 1 MΩ, < 100 pF (C93) | same (C89) |
| Coupling, grounding | dc or ac (< 3 dB down at 1 Hz); floating or grounded; CMRR > 75, 60, 40 dB typical by range (SG10 p.1-8) | ac, dc or ICP (C93) | ac or dc (C89) |
| ICP supply | 4.25 ± 1.5 mA at +26 to +32 V (SG10 p.1-8) | same (A65 p.2) | — |
| Alias protection | analog filters, 100 kHz (channel 1) and 50 kHz; out-of-band tones alias below −80 dBfs over 2.5–97.5 % of the span (DS15 p.5) | below −72 dBfs (A65 p.2) | "complete alias protection" (C89 p.153) |
| Source | ±5 V peak ac, ±10 V dc; < 5 Ω; ±4 % at 1 kHz; flatness ±1 dB; harmonics and spurs below −60 dBc under 30 kHz, −40 dBc above (SG10 PDF 29 / p.1-11) | ±5 V peak, < 5 Ω (A65 p.3) | ±5 V peak; spurs below −60 dB to 10 kHz (C89 p.156) |
| Timebase | ±30 ppm (DS15 p.4) | ±30 ppm (A65 p.1) | ±0.003 % (C89 p.155) |
| Tachometer | 0.5–2048 pulses per revolution, 5–491 519 RPM, ±100 ppm typical (DS15 p.7) | up to 800 kHz pulse rate (A65 p.3) | — |
| Storage, interfaces | floppy (MS-DOS, LIF), NVRAM and RAM disks, GPIB (SCPI 1992), serial, parallel, VGA (DS15 p.3; SG10 PDF 30) | floppy; 400 kB to 6.4 MB memory (C93) | LIF disc, HP-IB (C89 p.156) |
| Weight | 15 kg (DS15 p.9) | — | 22 kg (C89 p.156) |

List prices: 35660A $12 500 (1989), 35665A $13 250 (1993), 35670A $16 900 plus $5 000 for AY6 (1993).

### 1.5 Dates

The 35660A's manuals are dated July 1988, and the 1989 catalogue marks it new (C89 PDF 8, PDF 158); it is last in the
1992 selection guide (C92 PDF 222). The 35665A's operator's guide is dated September 1991 and the 1991 catalogue marks
it new (C91 PDF 141); it has catalogue pages through 1999 and is absent in 2001. The 35670A is among the new products of
the 1993 catalogue (C93 PDF 35, PDF 217). Keysight's product page states that the 35670A was discontinued on 1 December
2018 (last order 30 November 2018); the May 2015 data sheet had announced 1 December 2016 (DS15 p.1), a notice that the
December 2017 revision no longer carries (DS17 p.1). Keysight points audio measurements to the U8903B (DS15 p.1).

### 1.6 Disagreements between the documents

Input capacitance 90 µF (DS15) against 90 pF (SG10): DS15 is wrong. Minimum resolution "122 mHz" (SG10) against
122 µHz (DS15): 195.3 mHz/1600 = 122 µHz. Unresolved: 4-channel minimum span 97.7 mHz (DS15) or 48.8 mHz (SG10); CMRR
on high ranges > 50 dB (DS15) or > 40 dB (SG10); tachometer level resolution; order-tracking ramp 1000 or 750 RPM/s; ac
supply 90–264 V or 100–240 V.

## Part 2. The 3561A, 3562A and 3563A (1983 to the early 1990s)

The 3561A is a one-channel FFT analyser, the 3562A a two-channel one, and the 3563A a two-channel control systems
analyser with digital inputs and a digital source, "a compatible superset of the popular HP 3562A" (D14 p.132). All
three cover about dc to 100 kHz, sample at 256 kHz with a 13-bit two-pass ADC (the 3562A reuses the 3561A's design,
D9 p.9) and specify 80 dB dynamic range.

### 2.1 Documents

| Code | Title, part number, edition | Source | SHA-256 | Pages |
|---|---|---|---|---|
| D1 | Model 3561A Dynamic Signal Analyzer Operating Manual, 03561-90002, Dec 1985 | https://xdevs.com/doc/HP_Agilent_Keysight/HP%203561A%20Operating.pdf | 535338037237 | 223 |
| D2 | Service Manual Model HP 3561A, Volume I, 03561-90010, Mar 1990 | https://archive.org/download/hp_3561A/3561A.pdf | 06c643acc1b5 | 277 |
| D3 | Hewlett-Packard Journal, Dec 1984 (the 3561A articles, pp. 4–20, 28) | https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1984-12.pdf | dd46f78eccdc | 36 |
| D4 | Model 3562A Dynamic Signal Analyzer Operating Manual, 03562-90001, Oct 1985 | https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03562-90001%203562A%20Operating%20Oct85.pdf | 29d25fbd9d25 | 347 |
| D5 | Service Manual Model 3562A, 03562-90010, Sept 1985 | https://archive.org/download/hp_3562A/3562A.pdf | 17429e35c0cd | 571 |
| D6 | Model 3562A Programming Manual, 03562-90031, Oct 1985 | https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03562-90031%203562A%20Programming%20Oct85.pdf | 02e1a7566f2d | 245 |
| D7 | HP 3562A brochure with specifications, 5954-7958, undated | https://hparchive.com/Brochures/HP-3562A-Brochure.pdf | f568776f9466 | 18 |
| D8 | 3562A Field Training Manual (HP sales training), Dec 1984 | https://hparchive.com/Brochures/HP-3562A-Field-Training | 92e391c33ef6 | 31 |
| D9 | Hewlett-Packard Journal, Jan 1987 (the 3562A articles, pp. 4–37) | https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/journals/1987-01.pdf | 9e7d95132d39 | 48 |
| D10 | HP 3563A Operating Manual, Volume I, 03563-90000, Feb 1990 | https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V1%20Feb90.pdf | 5b3574267c5e | 480 |
| D11 | HP 3563A Operating Manual, Volume II, 03563-90000, Feb 1990 | https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V2%20Feb90.pdf | 736e884340c2 | 233 |
| D12 | HP 3563A Installation Guide, 03563-90007, Oct 1989 (chapter 2: specifications) | https://archive.org/download/manualzilla-id-7029552/7029552.pdf | 5842dcf39a2f | 202 |
| D13 | HP Catalog 1985 (3561A pp. 627–629, 3562A pp. 630–632) | https://hparchive.com/Catalogs/HP-Catalog-1985.pdf | d4309999a57a | 701 |
| D14 | HP Catalog 1990 (3563A and 3562A pp. 132–135) | https://hparchive.com/Catalogs/HP-Catalog-1990.pdf | 9e38a8ad08f2 | 767 |
| D15 | HP Catalog 1993 (3561A p. 214; 3563A and 3562A pp. 220–222) | https://hparchive.com/Catalogs/HP-Catalog-1993.pdf | ebbc3f32aa46 | 660 |
| D16 | Application Note 243-2, Control System Development Using Dynamic Signal Analyzers, 5953-5136E, 1998 | http://web.archive.org/web/20070226234657id_/http://cp.literature.agilent.com:80/litweb/pdf/5953-5136E.pdf | 327fe5717d8f | 60 |
| D17 | Application Note 243-5, Control System Loop Gain Measurements, undated | https://www.qsl.net/iv3cve/hp/an/pdf/an_243-5.pdf | ddff6d73a424 | 23 |
| D18 | HP 3562A/3563A data sheet (German reseller copy) | http://web.archive.org/web/20241015120959id_/https://www.mikrocontroller.net/attachment/591063/hp_3562-63a-Datenblatt.pdf | 485be00b6594 | 4 |

Page mapping: D1 printed = PDF − 15 in chapter I; D2 pp.1-7 to 1-9 = PDF 25–27; D5 p.1-7 = PDF 14; D6 p.1-2 = PDF 8;
D8 printed = PDF − 2; D10 p.2-4 = PDF 41, p.3-13 = PDF 70, p.8-25 = PDF 318, p.10-1 = PDF 352; D11 p.15-2 = PDF 13,
p.16-2 = PDF 37; D12 pp.2-1 to 2-5 = PDF 15–19; D13 and D14 PDF = printed + 5. Not obtained: the 3563A programming
reference (03563-90005) and getting-started guide (03563-90001), and Product Note 3562A-4 on nonlinear distortion
(cited in D17 p.23).

### 2.2 Feature marks (best model)

Sections read for the N marks: D1 preface and chapter I; D2 Table 1-4; D3 pp.3–18; D5 pp.1-7 to 1-8; D6 chapter 1;
D7 specifications; D8 pp.17–23; D9 pp.2–3, 8–9, 23–24; D10 contents and its complete index (PDF 462–479); D11
contents; D12 chapters 1–2; D13 to D15 product pages.

| # | Feature | Mark | Best model | Citation and reason |
|---|---|---|---|---|
| 1 | Oscilloscope with trigger | Y | all | "a low frequency digital storage oscilloscope" (D13 p.627); input, external, source and free-run triggers with pre- and post-trigger (D2 p.1-8; D10 p.2-4; D12 p.2-4) |
| 2 | Measurements on the trace | P | 3563A | Marker readout, peak search, band power (rms), average value, slope (D10 pp.8-25 to 8-30; D1 pp.19–21); no peak-to-peak or crest factor |
| 3 | Averaged FFT spectrum | Y | all | rms, exponential, time, peak hold, 1 to 16 383 averages (D2 p.1-8; D8 p.18) |
| 4 | Fractional-octave bands | Y | 3561A | 1/3 and 1/1 octave from FFT data to ANSI Class III (D2 p.1-8; D3 pp.9–10); omitted from the 3562A (D8 p.20) |
| 5 | Zoom FFT | Y | all | Narrowest zoom 0.25 Hz (3561A) and 20.48 mHz (3562A, 3563A) (D2 p.1-7; D5 p.1-7; D10 p.3-63) |
| 6 | Spectrogram or waterfall | Y | 3561A | "MAG MAP" of up to 60 traces (D1 pp.32–33; D3 pp.10–11); not on the 3562A (D8 p.20) |
| 7 | Frequency counter | P | 3562A, 3563A | Marker to peak at bin resolution; ±0.004 % of reading (D5 p.1-7; D10 p.8-26) |
| 8 | True-RMS voltmeter | P | all | Band-power marker, rms over a band (D1 p.19; D10 p.8-29) |
| 9 | Sound level meter | P | 3561A | Hardware A-weighting (ANSI S1.4-1971) and octave bands; SPL with engineering units (D2 p.1-7; D1 p.12; D15 p.214); no C weighting or IEC time weighting |
| 10 | Waveforms and noise | Y | 3563A | Random, burst random, chirp, burst chirp, fixed and swept sine, step, pulse, ramp, arbitrary, dc offset (D12 p.2-4; D7 back cover) |
| 11 | Sweeps | Y | 3562A, 3563A | Linear or log swept sine, up or down (D14 p.134; D10 pp.5-29 to 5-30) |
| 12 | Multitone, periodic noise | Y | 3561A | "PERIODIC NOISE", band-limited pseudo-random (D3 p.8 Fig. 4, p.15); periodic chirp on the 3562A (D10 p.3-18; D8 p.21) |
| 13 | Maximum-length sequence | N | — | Not documented as an MLS (D2 p.1-8; D10 index) |
| 14 | Arbitrary waveform | Y | 3563A | 2048-point waveform, ±1 V full scale (D10 pp.3-19 to 3-22; D14 p.132) |
| 15 | Modulation and bursts | P | 3563A | Bursts 1–99 % of the record, single or repeated pulse, step, ramp (D10 pp.3-13 to 3-15, p.8-31; D3 p.15); no AM or FM source |
| 16 | Tone locked to an FFT bin | P | 3563A | Periodic chirp on multiples of Δf; CUSTOM CHIRP tone relative to the record (D10 p.3-18, p.8-31) |
| 17 | Dither, J-test, jitter signal | N | — | Dither only inside the ADC (D3 pp.14–15) |
| 18 | THD and harmonic levels | Y | all | Harmonic markers to 20 harmonics, THD in dB or % (D10 p.8-27; D4 PDF 182; D3 p.5; D1 p.21) |
| 19 | THD+N | N | — | No notch-and-integrate function (D10 index, pp.8-25 to 8-30) |
| 20 | SNR, SINAD, ENOB, noise | P | 3563A | Noise density in V/√Hz and band power (D10 p.8-10, p.8-29; D14 p.133) |
| 21 | Dynamic range at −60 dBFS | N | — | Not provided |
| 22 | IMD, SMPTE and DIN | P | all | Sideband power up to 10 sidebands each side, as a ratio to the carrier on the 3561A (D10 p.8-28; D1 p.21) |
| 23 | IMD, CCIF, DFD, MD | N | — | Relative markers only (D4 PDF 180) |
| 24 | Dynamic IM | N | — | Not provided |
| 25 | Multitone TD+N | N | — | Not provided |
| 26 | Distortion against frequency, stepped | N | — | Swept sine measures the fundamental only (D10 chapter 5; D8 pp.17–19) |
| 27 | Harmonics from a sweep | N | — | Not provided |
| 28 | Distortion against level | N | — | Not provided |
| 29 | Crosstalk | P | 3562A, 3563A | Two-channel response between driven and undriven channels (D7 p.16) |
| 30 | Log-sweep impulse response | N | — | Impulse response only from an FFT response (D8 p.17; D10 p.2-4) |
| 31 | Reference channel, coherence | Y | 3562A, 3563A | Two-channel response with coherence; reference channel in swept sine (D7 p.16; D10 index) |
| 32 | Stepped-sine response | Y | 3563A, 3562A | Single-point Fourier transform with auto gain, auto resolution (2 dB threshold), integration time (D10 p.2-4, pp.5-10 to 5-11, 5-29 to 5-30) |
| 33 | Noise or periodic-noise response | Y | all | Random, burst random, periodic chirp, burst chirp (D10 pp.3-16 to 3-18; D13 p.627) |
| 34 | MLS response | N | — | Not provided |
| 35 | Windows, phase, group delay | P | 3563A | Flat top, Hann, uniform, force, exponential, user windows and phase; no group delay (D5 p.1-7; D10 p.2-13) |
| 36 | Fractional-octave smoothing | N | — | Not provided |
| 37 | Decay views | P | 3561A | Spectral map of time capture stepped through the record (D3 p.9; D1 pp.32–33) |
| 38 | Clock-drift correction | N | — | One sample clock; external 1, 2, 5 or 10 MHz reference and external sampling (D7 p.17; D10 p.3-64) |
| 39 | Loopback calibration | P | all | Internal auto-calibration of gain, phase and common-mode rejection (D10 pp.7-43 to 7-44; D3 p.18) |
| 40 | Impedance with a reference resistor | P (inference) | 3562A, 3563A | Z = R H/(1 − H) with the built-in T/(1 − T) math (D11 pp.15-2, 15-4); not described as such |
| 41 | Component values | N; P in the matrix | — | FREQ & DAMP marker fits frequency and damping (D10 p.8-29); marked P in the matrix as for the 35670A, since Q = 1/(2ζ) |
| 42 | Thiele-Small parameters | N | — | Not provided |
| 43 | Microphone and SPL calibration | P | 3561A | Engineering units per channel (D10 p.7-45; D15 p.214) |
| 44 | Room parameters | N | — | Not provided |
| 45 | STI | N | — | Not provided |
| 46 | Equaliser design | N | — | Not provided |
| 47 | Directivity | N | — | Nyquist and demodulation polar plots only (D10 p.2-13) |
| 48 | Calibration in volts | Y | all | dBV, Vrms, Vpk, ±0.15 dB (D2 p.1-7; D7 p.17) |
| 49 | Recording, offline analysis | Y | 3562A, 3563A | Capture of up to 20 480 samples; time throughput to an HP-IB disc of up to 32 767 records, re-analysed with zoom and demodulation (D10 pp.2-4, 9-4 to 9-5; D8 p.19; D3 p.9) |
| 50 | Export and import | Y | 3563A | ASCII, ANSI binary or internal binary over HP-IB (D6 p.1-6); PC file utilities, option 921 (D14 p.133) |
| 51 | Automation interface | Y | 3563A | HP-IB on all; auto sequences of up to 99 lines (D6 p.1-2; D10 pp.10-1 to 10-2; D8 p.22; D2 p.1-9) |
| 52 | Simulated input | P | 3562A, 3563A | Data blocks loaded over HP-IB; synthesised responses (D6 p.1-6; D11 chapter 17) |
| 53 | Uncertainty estimates | N | — | Coherence weights the curve fit (D11 16-35); no uncertainty shown |
| 54 | Pulse-height spectrum | N | — | Histogram, PDF and CDF of samples only (D7 p.16) |
| 55 | Reports lost input buffers | Y | 3562A, 3563A | "Real Time" when there were no gaps; the throughput header counts real-time records (D10 p.3-62, p.9-5; D8 p.18) |
| 56 | Digital filters on the signal | P | all | Decimating and zoom filters (D10 p.2-7; D3 pp.12–13) |
| 57 | Delay finder | Y | 3562A, 3563A | Cross- and auto-correlation (D7 p.16; D10 p.2-6) |
| 58 | Long-term logging with alarms | P | 3562A, 3563A | Throughput logging; no limit test (D10 pp.9-4 to 9-5) |
| 59 | Automated test runs and reports | Y | 3563A | Preset auto sequences with gain and phase margins; HP-GL plots (D10 pp.10-6 to 10-7, p.11-38; D14 p.133; D2 p.1-9) |

### 2.3 Analyser features the matrix lacks

- Curve fitter (3562A; z-domain added on the 3563A): up to 40 poles and 40 zeros, user or automatic order, coherence
  weighting, fixed known poles, zeros and delays (D11 pp.16-2 to 16-3; D13 p.630; D8 p.21; D14 p.133); a 10/10 fit in
  under 60 s, 40/40 in under 8 min (D8 p.19).
- Synthesis from pole-zero, pole-residue or polynomial tables in s or z, with delay and zero-order hold; s–z
  conversion by impulse-invariant, step-invariant or bilinear transform (D11 chapter 17; D14 p.133).
- Swept sine with auto resolution, auto gain, auto or fixed integration, sweep hold, manual sweep, source limits; "up
  to 140 dB" dynamic range (D14 p.132; D10 pp.5-10 to 5-11, 5-29 to 5-30; D9 p.23).
- Log-resolution FFT: 80 proportional filters per decade over 1 to 5 decades (D13 p.630; D8 p.18).
- Histogram, PDF and CDF (D7 p.16); auto- and cross-correlation (D7 p.16); orbits (D7 p.16).
- AM, FM and PM demodulation on zoom measurements, with an auto-carrier mode, feeding averaging, response, correlation
  and histograms (D9 pp.23–24).
- Engineering units per channel (D10 p.7-45).
- Math on traces, including T/(1 − T), FFT and inverse FFT (D11 pp.15-2 to 15-5; D2 p.1-9).
- Auto sequences with loops, timed pauses and autostart (D10 p.10-2).
- Gain and phase margin, FREQ & DAMP markers, CUSTOM CHIRP (D10 pp.8-25 to 8-31); Nyquist and Nichols displays (D10
  p.2-13).
- Order analysis through external sampling from a tachometer and ratio synthesizer (D1 p.13; D10 pp.3-64 to 3-65).
- Time throughput to disc, 10 kHz on one channel or 5 kHz on two with CS/80 drives (D10 p.9-5).
- Digital inputs and a 16-bit digital source on the 3563A (D12 p.2-3).
- Impact-testing aids (D8 p.20; D14 p.133); ICP supply on the 3561A (D2 p.1-7); floating differential inputs.

### 2.4 Hardware specifications

| Item | 3561A | 3562A | 3563A |
|---|---|---|---|
| Channels, frequency | 1; 125 µHz to 100 kHz (D2 p.1-7) | 2; 64 µHz to 100 kHz (D5 p.1-7) | 2 analog plus digital pods; 64 µHz to 100 kHz (D12 p.2-1) |
| ADC, sample rate | 13-bit two-pass converter with dither; 256 000 Sa/s (D3 pp.13–15) | same design (D9 p.9); "13 bits plus sign", ≥ 80 dB (D8 p.17) | 256 kHz (D10 p.3-64) |
| Dynamic range | distortion, spurious and alias products ≥ 80 dB below the input range (D2 p.1-7) | all distortion, spurious and alias products ≥ 80 dB below full scale, 16 averages (D7 p.17) | same (D12 p.2-2) |
| Noise floor | flat top, 50 Ω: < −131 dBV (−141 dBV/√Hz) 20 Hz–1 kHz; < −120 dBV (−150 dBV/√Hz) 2–100 kHz (D2 p.1-7) | −51 dBV range: < −126 dBV (−134 dBV/√Hz) 20 Hz–1 kHz; < −116 dBV (−144 dBV/√Hz) 1–100 kHz (D7 p.17); −115 dBV in D14 p.135 | < −126 dBV (−134 dBV/√Hz); < −115 dBV (−144 dBV/√Hz) (D12 p.2-2) |
| Absolute accuracy | ±0.15 dB ±0.015 % of range, +27 to −40 dBV; ±0.25 dB ±0.025 % below (D2 p.1-7) | same (D5 p.1-8) | same (D12 p.2-2) |
| Phase | ±2° dc–10 kHz (D2 p.1-7) | ±2.5° below 10 kHz, ±12° to 100 kHz (D7 p.17) | same (D12 p.2-3) |
| Channel match | — | ±0.1 dB, ±0.5° (D5 p.1-8) | ±0.1 dB, ±0.5° analog (D12 p.2-2) |
| Input ranges | +27 to −51 dBV in 1 dB steps (D2 p.1-7) | same (D7 p.17) | same (D12 p.2-2) |
| Input, coupling | 1 MΩ ±5 %, ≤ 95 pF; ac or dc, ac −3 dB below 1.0 Hz (D2 p.1-7) | 1 MΩ, < 100 pF; crosstalk −140 dB; CMR 80 dB to 66 Hz (D7 p.17) | same (D12 p.2-3) |
| Maximum input | 42 V peak (D1 p.57) | ±42 V peak on +27 to −12 dBV ranges, ±18 V peak below (D7 p.17) | ±42 V peak (D10 p.1-7) |
| Alias protection | about 130 dB/octave, 105 kHz cutoff (D2 p.1-7) | 100 kHz filters, then digital filters; cannot be switched out (D9 p.9; D8 p.18) | assured at 256 kHz sampling (D10 p.3-65) |
| Lines | span/400, 1024-sample record (D2 p.1-7) | span/800, 2048-point record (D5 p.1-7) | 801 or 1024 lines (D10 p.3-59) |
| Real-time bandwidth | 7.5 kHz with fast averaging (D2 p.1-7) | 10 kHz on one channel, 5 kHz on two, fast averaging (D5 p.1-7) | same (D10 p.3-62) |
| Source | pseudo-random, random, impulse; 50 Ω; 0.7 V rms (D2 p.1-8) | random, chirps, fixed and swept sine; ±10 V peak ac + dc into ≥ 10 kΩ; flatness ±1 dB; distortion −60 dB to 10 kHz, −40 dB to 100 kHz (D7 back cover); −55 dB in D14 p.135 | adds step, pulse, ramp, arbitrary; −55 dB to 10 kHz (D12 p.2-4) |
| Timebase | ±0.003 % (D2 p.1-7) | ±0.004 %; external 1, 2, 5, 10 MHz reference (D5 p.1-7; D7 p.17) | ±0.004 % (D12 p.2-1) |
| Interfaces | HP-IB, HP-GL plotters (D2 p.1-9) | HP-IB with controller capability, about 60 kB/s (D6 p.1-2; D8 p.22) | HP-IB, discs (D12 p.2-5) |
| Weight | 15 kg (D2 p.1-9) | 26 kg (D7 back cover) | 27 kg (D12 p.2-5) |

List prices in 1993: 3561A $14 000, 3562A $21 600, 3563A $26 900 (D15); in 1990, 3562A $19 900 and 3563A $24 900
(D14 p.135).

### 2.5 Dates

The 3561A was introduced in October 1983 ("We introduced the first of our new products, the single-channel HP 3561A,
in October 1983", D8 p.3), the 3562A in 1984 (D8 p.3; first service-manual serial 2435A00101, D5), and the 3563A in
1989–1990 (installation guide dated October 1989, "NEW" in the 1990 catalogue, D14 p.132). All three are still in the
1993 catalogue (D15); no discontinuation date was found. Keysight's pages list them as obsolete, without dates.

### 2.6 Disagreements and judgement calls

Noise floor −116 dBV (D7) or −115 dBV (D12, D14); source distortion −60 dB (D7) or −55 dB (D14); disc throughput
10/5 kHz (D5, D10) or 12.5/6.25 kHz (D7, D12, D14). Judgement calls: row 13 N because no document calls the
pseudo-random source an MLS; row 38 N because one clock serves source and inputs; row 40 P from the T/(1 − T) math,
an inference; row 22 P and row 23 N.

## Part 3. The column in the matrix

The matrix has one column for the analysers. Each row takes the best mark of any model, with the model and the
citation above. Where the two readings disagreed for the same kind of evidence, the matrix uses one rule: a P needs a
documented function that computes the quantity, so rows 23 (difference-frequency IMD by manual markers), 46
(compensation design, not an audio equaliser) and 54 (a sample histogram, not pulse heights) are N, and row 39
(self-calibration of the inputs, not of the output) and row 41 (Q from the damping marker) are P.
