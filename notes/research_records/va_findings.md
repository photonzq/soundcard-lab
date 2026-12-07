## Visual Analyser (VA): survey findings, read 2026-12-07

Research record, kept unchanged except that local paths now point at the copies kept in
this project (sources/va/ for downloads, scripts_archive/research_helpers/va/ for helper scripts), and that one remark
about the acknowledgements page that does not concern the survey is left out. The local copies of the
acknowledgements pages (en_ and it_acknowledgements.html) are not kept; their URL is given in section I.

**What was read.**
- The whole current English site at sillanumsoft.org (about 40 pages). The key Italian pages were checked against it,
  and they match.
- The preserved legacy site (index, downloads, changelog, product details, help, licence, ZRLC, hardware, IMEKO).
- Two licence PDFs: the current EULA and an older one.
- The IMEKO TC4 2008 paper (both the site copy and the imeko.info copy) and the Measurement 2011 paper.
- The 2010 PhD thesis: table of contents, §1.2–1.4, §5.1–5.4, 5.6, 5.9, the start of ch. 9, appendices 1 and 3, and
  the conclusions.
- A 2006 undergraduate thesis that the author published on the legacy site: table of contents, §1.2–1.6,
  §2.1–2.2.4, §6.1.4, and ch. 7 pages.
- The relevant parts of six magazine articles.

Every PDF was read from page renders at 160 dpi; text extraction was used only to find pages. The help archive
(Help.zip) and the all-articles ZIP were not downloaded, because archives were excluded.

**A note on quotes.** The report gives one verbatim quote (the licence line); every other claim is a close paraphrase
with an exact locator. Short UI labels, identifiers and file extensions are reproduced as names. Locators use the
source IDs from section I. For PDFs they give the printed page and the 0-based PDF index, as "p. N / idx M".

---

### A. Identity

**Name and developer.**
- The program is Visual Analyser ("VA"). It is written and maintained by Alfredo Accattatis and published under the
  name SillanumSoft. The EULA header reads "Alfredo Accattatis / Sillanum Software" (S4 p.1; S5 §"Why SillanumSoft?").
- The home URL https://www.sillanumsoft.org/ is confirmed. Its root page title is "Visual Analyser 27.06" (S1).
- Earlier addresses also appear in the sources:
  - The 2004 article pointed readers to elettronicain.it for the download (M1 p.39/idx 3).
  - A 2007 magazine article printed www.sillanumsoft.com (M3 p.95/idx 19).
  - The 2008 paper names www.simplify.it/va as well as sillanumsoft.org (P1 p.6/idx 5).
  - Version 8.30.21 is on an older site, hacca.altervista.org (L2).

**Latest version and release date.**
- The latest version is 27.06, which the home page calls the "Raffaele edition". The notes for 27.03 to 27.06 say
  only "minor bug fixes" (S2; S6, entries dated 2026).
- No release date is printed anywhere.
- Only the HTTP headers of the installers were requested, without downloading them. The current VAsetup.exe, VA32.exe
  and VA64.exe all show Last-Modified 4 Dec 2026 15:57 GMT (X2).
- The archived 26.x/27.x installers carry timestamps from 9 Oct 2026 (26.00) through 30 Nov (27.00) to 3–4 Dec
  (27.04/27.05). Older archived installers were re-uploaded on 16 Jul 2026, so their timestamps are not release dates.

**Maintenance.** VA is very actively maintained: the history page lists about 30 releases from 26.48 to 27.06, all in
2026 (S6). The EULA nonetheless disclaims any obligation to provide updates or support (S4 §9, p.3).

**First release.**
- The home page counts 2002 as the year of the first public releases (S2).
- The history page instead calls 2002 the start of development and puts the early public versions in 2004–2007 (S6).
  The EULA copyright starts in 2001 (S4 p.1).
- The earliest public description found is the author's Elettronica In article of Dec 2003/Jan 2004, which describes
  version 3.4 (M1 p.38/idx 2).

**Platforms.**
- **Windows** is the only native platform. VA ships as 32-bit and 64-bit executables (S3), and 64-bit support dates
  from the 2014 version (L3).
- **Windows 9x** support was dropped with 2009 HR (L3), although the legacy Italian page still lists Windows 9x to 11
  (L11).
- **Linux via Wine:** the author reports running VA under Wine, tested on Ubuntu, Mandriva and SuSE, and under
  CrossOver (P1 p.3–4/idx 2–3). The 2010 thesis puts the slowdown at about 10 % or less (P3 p.239/idx 238), and the
  legacy index repeats the Wine claim for version 26 (L1).
- **Kylix:** in 2006 a reduced-function Linux build via Kylix 3.0 was possible (P4 p.15–16/idx 14–15).
- **macOS:** none.
- The current site states no OS requirements.

**Distribution.**
- The download page offers the installer VAsetup.exe (25.1 MB) and standalone VA32.exe (22.8 MB) and VA64.exe
  (24.8 MB). The standalone files can be used portably and both include ASIO (S3; sizes from X2 Content-Length).
- An installer archive goes back to 9.06, and the old ISO images have been removed (S3).
- The download page warns that Defender flags the installer as Trojan:Win32/Wacatac.B!ml and calls it a likely false
  positive (S3). The legacy page blames the update-check code (L2).
- The 2007 installer was an InstallShield wizard (M3 p.116/idx 40). Nuova Elettronica also sold a CD with VA at the
  media cost of €5 (M3 p.95/idx 19).

**Version naming.** Names were numeric until 2007, then by year, then 25/26/27 with edition names.

| Version | Approx. date | Evidence |
|---|---|---|
| 3.4 | late 2003 | M1 p.38 |
| 8.0.6, 8.10, 8.30.10/.11/.19, 8.30.21 | 2006 | M2 p.3; P4 p.21; L3; L2 |
| 9.0, 9.0.1, 9.0.6 | 2007 | L3; M3 p.97 |
| 10.0 ("instead of VA 2007"), 10.0.5 NE | 2007–08 | L3; M4 p.103 |
| 2008 BETA-4 "80 bit" | 2008 | P1 Fig.1 title bar |
| 2009 HR | 2009 | L3 |
| 2010 beta, 2010 NE-XT, NE-XT v2.4 | 2010 | L2, L3 |
| 2011, 2012 | — | L2, L3, L1 |
| 2014.02 | 2014 | L2, S3 |
| 2019 beta, 2020 beta, 2021/"2022 R1", 2022 and 2024 "Silvia" betas | 2019–24 | L2, S3 |
| 25.60/25.70/25.78 ("Silvia") | — | S3, L1 |
| 26.00 beta to 26.93 | Oct–Nov 2026 | S3, S6, X2 |
| 27.00 to 27.06 ("Raffaele") | Nov–Dec 2026 | S2, S6, X2 |

A 26.86 screenshot already carries "(Raffaele)" in its title bar (S28 image).

---

### B. Licence and price

**The current statement.** The download page's "Visual Analyser — Freeware" box says: "Free for personal,
educational, scientific and commercial use." (S3, version 27.06.) The same box allows free redistribution of the
original, unmodified package. It forbids resale and unauthorised distribution of modified versions, and calls VA
proprietary with all rights reserved. It links to FreeLicense.pdf (S3; the Italian page is identical).

**The current EULA** (S4) is titled "Version 2026 - Draft"; the PDF was created on 25 Nov 2026.
- **§2 (p.1):** VA is proprietary freeware under a royalty-free licence. Personal, educational, scientific,
  professional and commercial use is allowed, explicitly including internal company use and paid consulting or
  measurement services for third parties. There is no limit on the number of installations.
- **§3 (p.1):** VA is freeware, not open source. The EULA grants no access to the source code and no right to
  distribute modified versions.
- **§4 (p.2):** Redistribution must be free of charge, with the complete, unmodified package and its notices intact.
  Selling or licensing VA for a fee needs written permission, but charging for services performed with VA is allowed.
- **§5 (p.2):** Reverse engineering is prohibited except where mandatory law permits it.
- **§6 (p.2):** VA does not by itself provide certified or traceable measurements and must not be the sole system in
  safety-critical uses.
- **§9 (p.3):** Donations are not licence fees and create no entitlement to support or features.
- **§10 (p.3):** Third-party components keep their own licences.
- **§12 (p.3):** Italian law governs.

**A conflicting older licence.** The legacy index still links VisualAnalyserLicense.pdf (L10, one page, PDF dated
5 Nov 2025).
- Article 1 allows personal and commercial use, and Article 3 even allows users to modify the software at their own
  risk.
- Article 4 forbids redistribution, accepting payment from third parties for using it, and letting third parties use
  it.

This contradicts the current page and EULA. The current download page links only the 2026 draft.

**Price and donations.**
- VA is free of charge. Voluntary PayPal donations are invited, and the support page says donors can receive enhanced
  e-mail support and propose improvements (S27; legacy L6).
- Buying the author's climate-change book is suggested as an alternative way to support the project (S27).
- The author considered a commercial edition several times and decided against it (S5; L7, which says 10.0 would
  probably have been the first commercial release).

**Source code.**
- The source is closed to the public (S4 §3).
- Historically the Tor Vergata research group did have the full source; the 2008 paper says this let them adapt VA
  quickly (P1 p.2/idx 1).
- The 2006 thesis prints excerpts of the main classes, including the FFT class (P4 table of contents, p.180).

---

### C. Software stack

**Language and IDE.** VA has always been C++ built with Borland/Embarcadero C++Builder. The current about page says
VA is written entirely in C++Builder and has always been free (S5). The toolchain over time:

| Period / version | Statement in the source | Source |
|---|---|---|
| 2003/04, v3.4 | Written entirely in C++ with intensive use of native Windows APIs and "no predefined frameworks"; about a 1 MB executable that ran in real time on a Pentium 133 with Windows 95 | M1 p.38/idx 2 |
| 2006, v8.10 | Borland C++Builder 6.0. VCL used only for less critical UI such as the capture windows. Own classes wrap the APIs for drawing, semaphores and the sound card. Over 35 000 lines in over 100 files, plus .dfm form files. Stayed on BCB 6 to keep Kylix compatibility. | P4 pp.15–19/idx 14–18 |
| 2006, v8.0.6 | Object-oriented C++, no "pre-packaged" software packages; the most critical sections written in assembly | M2 p.3/idx 1 |
| 2007, v9.0 / 9.0.6 | Compiled with Borland Developer Studio, then RAD Studio 2007 | L3 |
| 2008 | C++ Builder 2007 (Borland RAD Developer Studio); object-oriented, real-time, multithreaded; over 200 000 lines | P1 p.3/idx 2 |
| 2009 HR | Rebuilt with "BC++2009" | L3 |
| 2010 | C++Builder 2010. Acquisition uses the Windows API directly; UI and inspection windows use library objects whose source is available, plus the compiler's visual facilities. About 300 000 lines. | P3 p.91/idx 90; p.19/idx 18 |
| 2011 | Developed entirely in C++ "without using predefined library"; over 300 000 lines | P2 p.705/idx 4; p.707/idx 6 |
| 2014 | 64-bit support added | L3 |
| 2026, v26/27 | Written entirely in C++Builder; 32- and 64-bit builds | S5; S2; S3 |

**GUI framework.** The GUI uses Borland's VCL.
- The 2008 paper lists a "main VCL thread (user interface thread)" among VA's threads (P1 p.4/idx 3).
- The 2006 thesis names the "main vcl thread" (P4 p.35/idx 34) and the .dfm form files (P4 p.19/idx 18).
- Charts used **TeeChart**: the 2010 thesis says the .tee capture format is the one defined by the TeeChart display
  objects (P3 p.131/idx 130).
- Whether TeeChart is still used in v26/27 is not stated; current pages mention PNG and CSV export and never .tee.
- The current UI has a dark default "skin" with colours customisable from Setup (S2), and 2009 HR added "Runtime
  themes" (L3).

**Third-party code acknowledged in 2026** (S7):
- Nigel Redmon's biquad C++ class, used for the graphic and parametric equalisers.
- David Reid's dr_libs, used to read MP3, WAV and FLAC.
- Steinberg's ASIO SDK.

These are newer than the 2011 claim of using no predefined library.

**Runtime and deployment.**
- Historically VA was a single self-contained executable with no DLLs. The installer only added the help files,
  calibration examples and shortcuts (L2).
- Today the 32- and 64-bit executables can be used standalone (S3).
- The configuration lives in VA.ini. It used to sit in the program folder (M2 p.4/idx 2; M3 p.96/idx 20); a 26.86
  screenshot shows it under the user's AppData\Local\Visual Analyser folder (S28 image, status bar).

**Threads and numerics.**
- There were 7 threads in 2006 (P4 p.35/idx 34) and 8 in 2010, two permanent and the rest created on demand (P3
  p.27/idx 26).
- The acquisition thread runs at Windows "real-time" priority (P3 p.96/idx 95).
- VA uses 80-bit IEEE extended floats throughout (L3 "2009 HR"; P1 p.5/idx 4; P2 p.707/idx 6).

**Help and documentation.**
- Help is a set of per-window RTF files in a \help folder, opened by each window's Help button. The author invites
  users to write or fix these files (the "democratic help", L5).
- Current pages refer to integrated help topics such as ZRLC, FreqResp and WavePlayer (S16, S17, S21).
- A full "Visual Analyser Handbook" is announced as forthcoming (S10, S17, S19) and is planned for Amazon (L11).

**Update check.** The site's HTML says VA reads the page title "Visual Analyser XX.YY" to detect new releases (S1,
HTML comment).

---

### D. Audio I/O

**D1. Current back ends (v26/27).**
- VA offers MME, WASAPI and ASIO (S8 §"MME, WASAPI and ASIO"; S9 "Audio engines").
  - **WASAPI** is used event-driven for both capture and render, in shared and exclusive modes.
  - **ASIO** covers acquisition, generation, playback and recording, within the driver's resources and formats.
  - **MME** is kept for legacy devices and for VA functions that still depend on the traditional path.
- The media player follows the same choice of MME, WASAPI shared/exclusive or ASIO (S21).
- In the 26.86 screenshot the status bar shows "System = Wasapi", "Sampling = 48000Hz" and "Bit depth = 16bit" (S28
  image).
- **ASIO setup:**
  - The AsioSetup button in Settings / Dev opens the driver's control panel, and the user then picks an output channel
    pair in VA.
  - VA restores the saved output pair at startup.
  - Since 26.93, VA blocks driver changes while audio is in use (S8 §"Set up ASIO output"; S6 26.93).
  - Release 27.00 clarified ASIO4ALL handling (S6).
- **Not found anywhere:** DirectSound and WDM/kernel streaming are not mentioned in any page or PDF read. (Unverified
  background: ASIO4ALL is itself a wrapper over WDM kernel streaming.)

**D2. The historical API was MME (WinMM waveIn/waveOut).** The 2006 thesis documents it in detail.
- Input is opened with waveInOpen, with the WAVEFORMATEXTENSIBLE structure wrapped in a WaveFormat class.
- A circular queue of NUM_BUF WAVEHDR buffers is prepared and queued with waveInPrepareHeader and waveInAddBuffer (P4
  pp.31–34/idx 30–33).
- The driver signals each completed buffer through an event (CreateEvent and WaitForSingleObject, with a finite
  timeout) (P4 p.44/idx 43).
- The generator writes buffers with waveOutPrepareHeader and waveOutWrite (P4 pp.57–59/idx 56–58).

Around 2007 the author wrote that he ought to use ASIO but had no time to add it (L3, 8.30.10 notes). The "modern
audio APIs" arrived with the 2024–2026 Silvia editions and v26 (S6). The hardware-loop generation mode, LoopGen,
still exists only under MME (S17 §"Revised ZRLC").

**D3. How the device is chosen.**
- Input and output devices are selected separately, each with its own sample rate (P3 p.22/idx 21; P4 p.16/idx 15).
- The 2006 and 2007 In/Out Device tab had a Detect button and a "Supported Formats" grid for each device, covering
  11k–192k at 8 and 16 bit, mono and stereo, plus 24-bit and 32-bit flags. It also showed a detected range of
  100–200 000 Hz (P4 p.135/idx 134; M3 p.101/idx 25).
- At first start VA picked the first device in the list (M1 p.39/idx 3).
- The 26.86 main window has an I/O Device menu, an input selector (which includes "Get internal samples"), an output
  selector and a "Link IN/OUT" checkbox (S28 image). The ESS guide tells the user to disable Link IN/OUT, loopback and
  simulation before measuring (S16). What Link IN/OUT does is not documented.

**D4. Sample rate and bit depth.**
- **Sample rate.** No current maximum is stated anywhere.
  - In 2008 the sample rate was limited only by the card (P1 p.2/idx 1; L1).
  - In the version-8 era the generator's rate and resolution were independent of the analyser's, up to 192 kHz /
    24 bit (L4).
  - In v26 the analysis profiles pick the rate "appropriate to the audio mode", and an Advanced button exposes manual
    rate and point count (S11).
  - Exclusive WASAPI needs a format the device accepts, while shared mode may let Windows convert formats (S8).
- **Bit depth.** VA supported 8, 16 and 24 bit (P1 p.2/idx 1; M3 p.99/idx 23).
  - From 2010, cards that were not truly 24-bit were handled by packing 16- or 8-bit data into 24-bit words (L3, 2010
    NE-XT).
  - In 27.x the generator's TPDF dither is applied "at the 16-bit PCM conversion stage" (S14). This suggests the
    generator outputs 16-bit PCM, at least when dither is on (inference).
  - WAV files are read as 8/16/24/32-bit integer PCM. MP3 and FLAC are decoded to 16-bit PCM in RAM, so 24-bit FLAC
    is not preserved (S21 §"Formats and memory").
  - No floating-point sample formats are mentioned.

**D5. Channel count.**
- Every instrument is two-channel, A/Left and B/Right (P4 p.20/idx 19; S10).
- An n-channel version needs a specially recompiled build (P3 p.27/idx 26).
- Under ASIO the user selects one channel pair (S8).

**D6. Simultaneous output and input, and how they are synchronised.**
- **Full duplex.** Generation and acquisition run together, normally on one full-duplex card. Two different cards can
  also be used, one for each direction (P4 pp.16–17/idx 15–16). The author recommends a single device so the A/D and
  D/A share a clock (P3 p.21/idx 20; P2 p.704/idx 3).
- **Reference-channel method** (documented 2004–2007):
  - The generator output (for example white noise) drives the device under test and is also fed directly to one
    input.
  - The device's output goes to the other input.
  - The A−B spectrum in dB, which equals A/B, is the transfer function, and the card's own response cancels in the
    ratio (P4 p.150/idx 149 and p.172/idx 171, Fig. 40; M1 p.41/idx 5).
  - The channel menu includes A/B, B/A, A+B and X/Y (M3 p.100/idx 24).
- **ZRLC** measures the ratio of two channels with synchronous sampling (P2 pp.704–705/idx 3–4). For example:
  - $F_s = 81\,920$ Hz and $N = 8192$ give $\Delta f = F_s/N = 10$ Hz, with the test tone on a bin.
  - An inverted-notch IIR filter cleans the tone.
  - Inter-channel skew is corrected with an integer-sample software FIFO plus a fractional phase correction through a
    Hilbert FIR filter, calibrated by feeding the same signal to both channels.
  - The gain difference is corrected by the peak-to-peak ratio of the two channels.
  - The historical setting "Delay A ch (samples) = 1" is shown in M6 p.6/idx 5.
- **ESS frequency response** (v26/27, S16):
  - An "ESS Soundcard calibration" in loopback characterises the combined output-to-input path.
  - Acoustic sweeps last 8 s and cover 20 Hz–20 kHz, followed by silence and a capture tail, then deconvolution.
  - The gate reference starts at the strongest impulse peak.
  - No explicit measurement or compensation of output-to-input latency is documented.
- **Other details.** Distortion sweeps have a settling-time parameter (S15). The generator has an undocumented "Lock
  to FFT" checkbox (S28 image).

**D7. Latency and buffering.**
- WASAPI is event-driven and ASIO is used when low latency matters (S8).
- **Acquisition (2006–2010):** VA collected power-of-two blocks, for example 4096 samples at 40 960 Hz, which is
  100 ms per block (P3 p.94/idx 93; M1 p.40/idx 4). A RAM queue of buffers, sized dynamically from the rate and block
  size, absorbs scheduling delays (P3 pp.94–95/idx 93–94).
- **Generator:** latency is roughly N buffers times the buffer length; the thesis example is 5 × 4410 samples at
  44.1 kHz, about 0.5 s (P3 p.115/idx 114).
- **Block length:** the maximum acquisition block is 8 s from 26.87 on (S6).

**D8. Exclusive mode, bit-transparency and gain state.**
- WASAPI exclusive bypasses the shared mixer, while shared mode may convert formats (S8).
- SPL readings need the capture gain reported by Windows, so they are unavailable with ASIO inputs (S20).
- "Auto levels" works through a Windows endpoint and does not touch microphone gain (S16).
- Applying an input calibration locks VA's copy of the Windows input-volume control, so the calibration cannot be lost
  (P4 p.134/idx 133).
- Output calibration requires that device, format, volume and load stay unchanged (S19).
- "Get internal samples" analyses VA's own playback or generator digitally, bypassing DAC and ADC (S16, S21).
- The recorder can capture internal or loopback sources (S21), and the home page lists "acquisition from other
  applications" (S2; L1), but the mechanism is not documented. Older versions used Windows' "Wave out mix" or "Stereo
  Mix" input (M1 p.40/idx 4).

---

### E. Measurement features (v26/27 unless dated)

**Oscilloscope** (S10; L4; M3 p.101/idx 25; L3).
- Dual channel, with trigger level, slope and channel. A "Trig left" option triggers channel B from A (L3, 9.0).
- XY mode with Swap X/Y, and buffer zoom and scroll.
- Automatic measurements: frequency by zero crossing, mean, true RMS, peak, peak-to-peak, crest factor and form
  factor.
- Band-limited ("full D/A", Nyquist) reconstruction of the trace runs in dedicated threads and switches itself off
  when it would not change the display (P1 p.2/idx 1; P3 p.130/idx 129).
- Capture can start with no threshold, after a threshold crossing, or keep only samples above the threshold, with
  pre-trigger buffers (M3 p.101/idx 25).

**Spectrum analyser** (S11, S12, S28 image).
- Radix-2 decimation-in-time FFT on the current block (P3 p.96/idx 95). FFT size was 64–65 536 in 2007 (M3
  p.99/idx 23).
- Windows include Hann, Hamming, Blackman "and others" (S12); Bartlett is listed in 2004 (M1 p.43/idx 7).
- Overlap of 0, 50 or 75 %, and averaging (up to 200 in 2007, M4 p.102/idx 34).
- Scaling in Power, Amplitude or PSD; linear or logarithmic axes; octave bands from 1/1 to 1/24; Peak Hold.
- A phase spectrum that shows phase only where the amplitude exceeds a threshold (P3 p.97/idx 96).
- Interpolated peak estimation, up to 8 stored reference spectra (.varef), and analysis profiles (Fast, Balanced,
  Frequency detail) that display block duration and bin spacing.
- **Zoom FFT:** a chosen band with 0.25–60 s observation time, natural spacing $1/T$ and optional zero padding.
- **Custom Spectrum:** a Goertzel filter bank at arbitrary, including non-integer, frequencies, capped at a
  "practical" count (S13).
- Views: spectrogram, waterfall, interactive 3D, Morlet scalogram and "Wavelet 2D".
- Also real cepstrum, autocorrelation and correlogram, and normalised cross-correlation (S11; S10).

**Signal generator** (S14; P3 pp.110–116/idx 109–115; L4; L3; S28 image).
- Waveforms:
  - Sine, square, triangle and sawtooth with a variable shape, pulse, DC (for DC-coupled boards), and sweeps (linear
    or logarithmic, bidirectional, inverse RIAA).
  - White and pink noise with Gaussian, uniform or Student-t distributions (P3 p.26/idx 25).
  - Inter-channel phase.
  - Custom waveforms built from Fourier coefficients, a graphical harmonic editor or a freehand period, saved as .fun,
    with AM modulation. Harmonics at or above Nyquist are dropped.
- Square and triangle waves are synthesised as band-limited Fourier series. Version 10.0 also offered a fast "square
  aliased" option (L3).
- Two modes are available: real-time streaming through a buffer queue, or a one-shot buffer looped by the card's
  hardware ("Loop", or LoopGen under MME).
- Presets cover IMD (SMPTE, DIN, CCIF) and a 64-tone inverse-RIAA multitone.
- Further options: 16-bit TPDF dither, injection of chosen harmonics in dBc and degrees, a musical keyboard, a WAV
  player, and a tab labelled "Open File txt/Save gen".
- **DTMF:** no DTMF generator is documented; "DTMF" appears only as a keyword on the Custom Spectrum page (S13 meta).

**Frequency meter, counter and periodimeter.**
- In the frequency domain, the FFT peak is refined by zero padding of up to 20× in a low-priority thread (P1
  p.4/idx 3). In the time domain, VA uses zero crossing (L1).
- A counter with a threshold (L4) and a peak-harmonic threshold (L3, 2011).
- A resolution uncertainty of $u = \delta x/\sqrt{12} \approx 0.29\,\delta x$ (P3 p.108/idx 107).

**Voltmeter.**
- True RMS, peak-to-peak, mean and DC (DC only on DC-coupled boards), read in V, mV, dBV or SPL (P3 p.26/idx 25; S28
  image).
- Optional RMS uncertainty budget (S18).

**Level Meter** (S20). Analogue VU needles, peak and RMS in dBFS with a CLIP indicator, and SPL with Z/A/C weighting,
Fast or Slow time constants, and Leq, min and max.

**Distortion** (S15).
- **THD** uses harmonics H2 to H10 inside the analysis band.
- **THD+N** is the AC residual over the whole acquired band after removing a fitted fundamental.
- **IMD** is SMPTE-style: 60 Hz plus 7 kHz at about 4:1 on one channel, reporting the received ratio, the IMD index
  and the sidebands. DIN and CCIF presets exist only for spectrum viewing.
- **Sweeps** of THD and THD+N take start, stop, step, level and settling time, with a Curve Viewer and CSV export. A
  loopback curve ("Use as loopback") is shown next to the device curve rather than subtracted, because the
  contributions can add or cancel with phase.
- **History:** in 2008, THD-F (relative to the fundamental) or THD-R (relative to the total RMS) was selectable (M5
  p.91/idx 22). Compensation then worked by storing the generator's spectrum in loopback and subtracting it from the
  amplifier's spectrum (M5 p.76/idx 7 and p.82/idx 13; P1 p.2 "bias compensation").

**Frequency response and Bode** (S16).
- ESS, white-noise and impulse methods; gating; "Wavelet decay"; room Auto EQ and loudspeaker parametric proposals;
  and "Verify with player parametric EQ".
- Sessions save as .varoom, gate settings as .vasgate, and reports export PNG and CSV.
- Older tools:
  - The reference-channel A/B method (D6).
  - An "Edit Bode" window that collected a Peak Hold sweep (M1 p.42/idx 6).
  - A note saying that MLS and ESS were "soon" to come (L1).

**ZRLC impedance meter** (S17; S25; P2; L8).
- The unknown $Z_x$ is in series with a known $R_m$ and driven by the generator. The two inputs, buffered by op-amps,
  read $V_r$ and $V_z$, and $Z_x = R_m V_z / V_r$ is formed as a complex ratio from the FFT.
- The author's minimum external circuit is two op-amp buffers and a set of reference resistors, 10 Ω to 100 kΩ (L8).
- Outputs: $|Z|$, phase, R and X, series and parallel models, L, C, Q and D, plus a vector scope.
- "Capture Auto" sweeps on the FFT-bin grid. A "Mean" mode uses circular averaging of phase, and a partial uncertainty
  budget U* (including reference-resistor and residual gain/phase terms) can be exported as a CSV report.
- An LMS auto-bridge routine is still included (L8).
- Auto-ranging through relays was designed (the range is signalled by the amplitude of a 1 kHz tone on an output) but
  was untested (L8).

**Noise, SNR, SINAD, wow and flutter.**
- An "SNR" checkbox is present but greyed out in Settings / Spectrum in 2007 and in 26.68 (M3 p.99/idx 23; S28
  image).
- No SNR or SINAD procedure is documented, and wow and flutter is absent.

**Filters and equalisers.**
- Analyser-path filters: FIR low-pass, high-pass, band-pass and band-reject with a user-set number of taps (L3, 2011);
  IIR notch and inverted notch; allpass; "diode"; DC removal; custom FIR (L4; P3 p.26/idx 25; S23).
- 15- and 31-band graphic EQ.
- A 12-band parametric EQ per channel: −24 to +12 dB, Q from 0.1 to 50, built on biquads (S22).
- The player and the analyser have separate filter routes.

**Calibration.**
- Input: a known AC or DC level, given as RMS, peak or peak-to-peak, scales readings to V or dB. The result is saved
  as a .cal file per input and card (P1 p.5/idx 4; M3 p.99/idx 23).
- Output: a 1 kHz tone is read with an external RMS voltmeter and stored as .outcal (S19).
- Frequency compensation: custom curves (.cmp, cubic-spline interpolated) and A/B/C weighting (M4 pp.104–105/idx
  36–37; P3 p.237/idx 236).

**Capture and data logging** (P3 pp.130–140/idx 129–139; S21).
- Capture windows exist for scope, spectrum and phase, THD and ZRLC sweeps, and statistics.
- Curve fitting is available (spline, B-spline, linear).
- The WAV recorder works in RAM, continuous-file or numbered-segment modes.

**Uncertainty.**
- Type A statistics windows with histograms, and type B budgets from declared ADC parameters (quantisation, jitter,
  offset, gain, noise, linearity).
- A "Monte Carlo" virtual input device, now called Simulation in Settings / Dev (L3, 2011; S18).
- Offline Monte Carlo runs on captured data with a reproducible seed (S18).

**Other instruments.**
- Neural Analyser: an autoencoder with a 6-neuron bottleneck plus a Mahalanobis detector on 27 audio features; models
  saved as .vanm (S24).
- A chromatic and 88-key piano tuner (S14).
- A WAV, MP3 and FLAC media player (S21).

**MCA or pulse-height analysis.** Not present in any source. The closest features are threshold-gated capture and the
threshold counter.

**E2. Hardware companions.**
- **LX.1690** (Nuova Elettronica 232, 2007): a USB box built on a PCM2902 codec (KM1667 module). The articles are by
  Giacomo Barra (L9), and the LX.1690 board was Nuova Elettronica's design (M3).
  - Each input has a compensated ×1/×10/×100 attenuator (1.7/17/170 Vpp), 0.1 µF AC coupling (minimum 10 Hz), ±4 V
    zener clamps and a 40 kHz anti-alias filter.
  - The generator outputs are filtered twice at 30 kHz (24 dB/oct in total) and amplified up to about 14 Vpp. There
    is a 0–5 V square-wave output, and ±12 V supplies are derived from USB.
  - The kit cost €95 (M3 pp.84–86/idx 8–10; p.95/idx 19).
- **LX.1691:** a calibrator giving 1 Vpp at about 1.2 kHz. **LX.1691/B:** a bandpass filter for exercises (M3
  p.102/idx 26).
- **LX.1729** (Nuova Elettronica 238): a three-component switch box for the THD calibrate/measure procedure (M5
  p.82/idx 13).
- **LX.1746 USB impedance meter** (Nuova Elettronica 242, pp. 8–44).
  - The software and algorithms are credited to Accattatis (M6 p.2/idx 1), and the design was a collaboration with
    Nuova Elettronica (P3 pp.217–219/idx 216–218).
  - It uses a PCM2902 codec, a TDA7052 drive amplifier and NE5532 buffers.
  - Reference resistors from 10 Ω to 100 kΩ are selected by a six-position switch.
  - The quoted ranges at 1 kHz are 1 µH–100 H, 10 pF–1000 µF and 0.1 Ω–10 MΩ (M6 p.3/idx 2).
- **Third-party designs:**
  - Massimo Marucchi's ZRLC interface.
  - The WA7ZVY PCB, a redesign of the Nuova Elettronica impedance-meter board.
  - Giorgio Vasciaveo's interface with an OPA548 drive stage (S26).
  - Mario Rotigni's protected input front end (M7 p.52/idx 0).
  - ROGA Instruments used VA as the base software for its RogaDAQ2. That board is DC-coupled and metrologically
    characterised, which is how VA gained DC input and output (P3 p.218/idx 217; L1).

---

### F. Automation and data formats

**Automation.**
- No COM, ActiveX, DDE, scripting, SCPI or remote-control interface is documented in any source.
- The only documented command line is opening an audio file, through Windows file association, with an optional
  autoplay setting (S21 §"Open music with a double click").
- One custom build drove a stepper motor over RS232 for sensor tests; this was a specialised version, not a public
  feature (P3 p.19/idx 18).
- Text data can be copied to the clipboard for Excel (L3, 2010 NE-XT; P3 p.130/idx 129).

**Formats.**

| Kind | Formats | Sources |
|---|---|---|
| Capture files | .tee (TeeChart), .txt, clipboard text | P3 p.131/idx 130; L3 |
| Graphics | .wmf (legacy); .bmp screenshots (v10); PNG image saving and printing (v26) | L1; L3; S10, S11, S16 |
| CSV | Distortion sweeps, Mean report (ZRLC), FR curve export | S15; S17; S16 |
| Calibration | .cal (input), .outcal (output), .cmp (compensation curves) | P1 p.5; S19; M4 p.104 |
| Generator | .fun (custom functions and IMD presets); text-file waveform load/save | S14; S15; S28 image; L11 |
| Analysis and sessions | .varef (spectrum references), .varoom and .vasgate (ESS), .vapiano (tuner), .vanm and .vans (Neural Analyser) | S11; S16; S14; S24 |
| Audio | WAV recording; WAV/MP3/FLAC import | S21 |
| Configuration | VA.ini, plus named INI configurations | M3 p.96; M1 p.43 |

---

### G. Design choices worth copying or avoiding (assessment in this record, grounded in the developer's documents)

**Worth copying.**
1. **Blocking acquisition with a queue.** The acquisition thread blocks on a driver event (now WASAPI event-driven),
   and a RAM queue sized from the sample rate and block size absorbs scheduling delays (P3 pp.93–95; P4 p.44; S8).
2. **No-lock processing.** Most instruments run sequentially inside the acquisition thread to avoid locking, and only
   slow tasks get low-priority threads (P3 p.103). This is simple and robust, but it serialises all the work.
3. **Two generation modes.** Streaming through a queue allows live parameter changes at the cost of N-buffer latency;
   a hardware-looped buffer costs no CPU but needs an integer number of periods, cannot change live and in practice is
   mono (P3 pp.113–115; P4 p.60).
4. **Band-limited synthesis.** Sum the Fourier series below Nyquist (P3 p.111; S14), and offer an explicitly labelled
   "aliased" fast variant (L3).
5. **Coherent impedance measurement.** Put the test tone on a bin, share one clock, and correct inter-channel delay
   (integer FIFO plus Hilbert fractional phase) and gain from a same-signal calibration (P2 pp.704–705).
6. **The reference-channel transfer function.** Feed the generator into one input so the card's response cancels (P4
   p.150).
7. **A digital self-test path.** "Get internal" bypasses DAC and ADC, and a synthetic Simulation / Monte Carlo input
   device lets the software be tested without hardware (S16; S18).
8. **Context-tagged results.** Reference spectra are not overlaid when acquisition or calibration contexts differ,
   ZRLC starts a new series on context changes, and calibration locks the input-volume control. SPL is disabled under
   ASIO because the gain is unknown (S11; S17; P4 p.134; S20).
9. **Honest metrology wording.** VA reports partial uncertainty budgets with stated assumptions, and its pages are
   explicit about what a measurement is not (S18, S19, S16).
10. **Exposing the trade-offs in the UI.** Analysis profiles display block duration and bin spacing, and Zoom FFT
    shows its $1/T$ spacing (S11).

**Worth avoiding.**
11. **Naive loopback subtraction.** VA first subtracted the stored generator spectrum from the device spectrum (M5
    p.76). It now shows loopback and device curves separately because contributions add or cancel with phase (S15).
12. **Documentation debt.** The author admits there was never a proper help system (L5); a manual has been promised
    since about 2010 (L7, L8, L11) and is still "forthcoming" (S10).
13. **Fragile update checking.** The updater depends on the site's `<title>` (S1), and the update code is blamed for
    antivirus false positives (L2).
14. **A closed platform.** There is no automation interface and the program is Windows-only; channel counts above 2
    required a recompiled build (P3 p.27).

---

### H. Unknowns (not determinable from the sources read)

**Toolchain.**
- The exact C++Builder release used for v26/27.
- Whether VCL Styles or FireMonkey are used.
- Whether TeeChart is still used.
- Whether the 64-bit build keeps 80-bit long double. (Unverified background: x64 ABIs often map long double to
  64 bits.)

**Audio path.**
- Which MME, WASAPI and ASIO calls and formats v26/27 actually uses, the maximum sample rate and bit depth per back
  end, and whether 24/32-bit or float output is possible. The 16-bit dither stage hints at a 16-bit generator path.
- How "acquisition from other applications" is done (possibly WASAPI loopback, unverified).
- What "Link IN/OUT", "Lock to FFT" and "Board flattening" do.
- Whether ESS measures or compensates output-to-input latency.
- No latency figures exist for the current version.

**Measurements.**
- Whether THD-F/THD-R and generator-spectrum compensation survive in the 26.80+ Distortion tool.
- Whether SNR or SINAD were ever implemented.

**Release dates.** Release dates are known only from server timestamps.

**Documents not read.** The content of the integrated help files (RTF, inside the installer and Help.zip) was not
read because archives were excluded.

**IMEKO 2008 DOI.** No DOI was found for the IMEKO 2008 paper. Crossref lists only the Measurement 2011 paper among
VA-related works; a 2009 IEEE MeMeA paper with Accattatis as co-author is about a mammography DICOM tool, not VA (X1).

---

### I. Sources

**I1. The author's papers and theses, and what they support.**
- **P1.** A. Accattatis, M. Salmeri, A. Mencattini, G. Rabottino, R. Lojacono, "Visual Analyser: a Sophisticated
  Virtual Measurements Laboratory for Students", 16th IMEKO TC4 Symposium, Florence, 22–24 Sep 2008 (paper
  IMEKO-TC4-2008-073; no DOI found). It supports C++ Builder 2007, the main VCL thread, the 7-thread architecture,
  semaphore-based acquisition and over 200 000 lines; Wine compatibility, 80-bit floats, .cal calibration, the
  freeware licence, and the in-group availability of source code. It describes the "2008 BETA-4" version.
- **P2.** A. Accattatis, G. Saggio, F. Giannini, "A real time FFT-based impedance meter with bias compensation",
  *Measurement* 44 (2011) 702–707, doi:10.1016/j.measurement.2011.01.008. It supports the ZRLC method (coherent
  sampling, the FIFO and Hilbert phase correction, gain correction, the shared-clock argument and the PCM2902 + LM358
  prototype) and VA's claims of C++ "without predefined library" and over 300 000 lines.
- **P3.** A. Accattatis, PhD thesis *Strumentazione virtuale per la misura di grandezze elettriche e calcolo
  dell'incertezza*, Univ. Roma Tor Vergata, XXII ciclo (PDF dated May 2010). It supports C++Builder 2010, direct API
  acquisition, TeeChart, the queue and thread design, the generator modes, capture formats, uncertainty, the ZRLC
  hardware and ROGA. It describes VA 2010.
- **P4.** A. Accattatis, undergraduate thesis *Sviluppo di uno strumento virtuale real-time per la generazione,
  analisi e acquisizione di segnali*, Tor Vergata, academic year 2005/06. It supports BCB 6.0 with limited VCL, the
  waveIn/waveOut MME code, event signalling, the 7 threads, the In/Out device dialog and the A/B transfer-function
  method. It describes v8.10.

**I2. Full source list.** All sources were read 2026-12-07. Local copies are under sources/va/.

*Current site (describes 27.0x unless noted).*

| ID | Page | Local file |
|---|---|---|
| S1 | https://www.sillanumsoft.org/ | sources/va/html/www.sillanumsoft.org_.html |
| S2 | https://www.sillanumsoft.org/en/index.html | sources/va/html/www.sillanumsoft.org_en_index.html.html |
| S3 | https://www.sillanumsoft.org/en/download.html | sources/va/html/www.sillanumsoft.org_en_download.html.html |
| S4 | https://www.sillanumsoft.org/assets/docs/FreeLicense.pdf (EULA "Version 2026 - Draft", 4 pp.) | sources/va/pdf/FreeLicense.pdf |

S5–S27 are the following pages, each at https://www.sillanumsoft.org/en/NAME.html and saved locally as
sources/va/html/en_NAME.html (except acknowledgements, not kept):

| ID | NAME |
|---|---|
| S5 | about |
| S6 | history |
| S7 | acknowledgements (not kept locally) |
| S8 | sound-cards |
| S9 | features (page title says 27.02) |
| S10 | oscilloscope |
| S11 | spectrum |
| S12 | fft |
| S13 | custom-spectrum |
| S14 | generator |
| S15 | distortion |
| S16 | frequency-response |
| S17 | zrlc |
| S18 | uncertainty |
| S19 | calibration |
| S20 | level-meter |
| S21 | recorder |
| S22 | equalization |
| S23 | filters |
| S24 | neural-analyser |
| S25 | hardware |
| S26 | community |
| S27 | support |

- **S28:** screenshots.html, plus three screenshot images: https://www.sillanumsoft.org/assets/img/va-main-2686.png
  (VA 26.86), https://www.sillanumsoft.org/assets/img/spectrum-analysis-profile-2668.png (26.68),
  https://www.sillanumsoft.org/assets/img/output-calibration-2686.png (26.86). Local: sources/va/img/.
- The Italian equivalents are saved as sources/va/html/it_*.html.

*Legacy site (FrontPage; headers say "current v. 26 Silvia edition"; stamps Oct–Nov 2024).*

| ID | URL | Local file |
|---|---|---|
| L1 | https://www.sillanumsoft.org/legacy/index.htm | sources/va/html/legacy_index.htm |
| L2 | https://www.sillanumsoft.org/legacy/download.htm | sources/va/html/legacy_download.htm |
| L3 | https://www.sillanumsoft.org/legacy/news.htm (changelog 8.10 to 25) | sources/va/html/legacy_news.htm |
| L4 | https://www.sillanumsoft.org/legacy/prod01.htm (says it was updated up to v8) | sources/va/html/legacy_prod01.htm |
| L5 | https://www.sillanumsoft.org/legacy/help1.htm | sources/va/html/legacy_help1.htm |
| L6 | https://www.sillanumsoft.org/legacy/Buy.htm | sources/va/html/legacy_Buy.htm |
| L7 | https://www.sillanumsoft.org/legacy/about_the_author.htm | sources/va/html/legacy_about_the_author.htm |
| L8 | https://www.sillanumsoft.org/legacy/ZRLC.htm (describes 2010 NE-XT) | sources/va/html/legacy_ZRLC.htm |
| L9 | https://www.sillanumsoft.org/legacy/hardware.htm | sources/va/html/legacy_hardware.htm |
| L10 | https://www.sillanumsoft.org/legacy/Download/VisualAnalyserLicense.pdf | sources/va/pdf/legacy_VisualAnalyserLicense.pdf |
| L11 | https://www.sillanumsoft.org/legacy/Italiano/index.htm | sources/va/html/legacy_Italiano_index.htm |
| L12 | https://www.sillanumsoft.org/legacy/Imeko.htm | sources/va/html/legacy_Imeko.htm |
| L13 = P4 | https://www.sillanumsoft.org/legacy/Download/ThesisVA.pdf (190 pp.) | sources/va/pdf/legacy_ThesisVA.pdf |

*Papers and theses.*

| ID | URL | Local file |
|---|---|---|
| P1 | https://www.sillanumsoft.org/assets/docs/imeko-2008.pdf | sources/va/pdf/imeko-2008.pdf |
| P1 (IMEKO copy) | https://www.imeko.info/publications/tc4-2008/IMEKO-TC4-2008-073.pdf | sources/va/pdf/IMEKO-TC4-2008-073.pdf |
| P2 | https://www.sillanumsoft.org/assets/docs/elsevier-measurement-2011.pdf (idx 0 is the Elsevier cover sheet; idx 1–6 are pp. 702–707) | sources/va/pdf/elsevier-measurement-2011.pdf |
| P3 | https://www.sillanumsoft.org/assets/docs/phd-thesis.pdf (printed page = idx + 1) | sources/va/pdf/phd-thesis.pdf |

*Magazine articles and hardware documents.*

| ID | Source | Pages | Local file |
|---|---|---|---|
| M1 | Elettronica In Dec 2003/Jan 2004, by the author (v3.4): https://www.sillanumsoft.org/assets/docs/va-article.pdf | idx 1–8 = pp. 37–44 | sources/va/pdf/va-article.pdf |
| M2 | Fare Elettronica Nov 2006, part 1 (v8.0.6): https://www.sillanumsoft.org/assets/docs/fare-elettronica-part1.pdf | idx 1 = p.3, idx 2 = p.4 | sources/va/pdf/fare-elettronica-part1.pdf |
| M3 | Nuova Elettronica 232, Sep/Oct 2007 (v9.0.1): https://www.sillanumsoft.org/assets/docs/nuova-elettronica-232.pdf | idx 8 = p.84, idx 19 = p.95, idx 23 = p.99, idx 25 = p.101, idx 40 = p.116 | sources/va/pdf/nuova-elettronica-232.pdf |
| M4 | Nuova Elettronica 233 (v9/10): https://www.sillanumsoft.org/assets/docs/nuova-elettronica-233.pdf | idx 32–37 = pp. 100–105 | sources/va/pdf/nuova-elettronica-233.pdf |
| M5 | Nuova Elettronica 238, THD: https://www.sillanumsoft.org/assets/docs/va-thd.pdf | idx 7 = p.76, idx 13 = p.82, idx 22 = p.91 | sources/va/pdf/va-thd.pdf |
| M6 | USB Impedance Meter, English adaptation of NE 242: https://www.sillanumsoft.org/Download/USB_Impedance_Meter_English_Illustrated.pdf | 11 unnumbered pages | sources/va/pdf/USB_Impedance_Meter_English_Illustrated.pdf |
| M7 | Fare Elettronica 279 (Rotigni): https://www.sillanumsoft.org/assets/docs/hardware-pc-fe279.pdf | idx 0 = p.52 | sources/va/pdf/hardware-pc-fe279.pdf |

*Other.*
- **X1.** Crossref query https://api.crossref.org/works?query.author=Accattatis, saved as
  sources/va/html/crossref_accattatis.json.
- **X2.** HTTP HEAD responses (Last-Modified and Content-Length only; no body downloaded) for
  https://www.sillanumsoft.org/Download/VAsetup.exe, VA32.exe, VA64.exe and the archived VAsetupNNNN.exe and
  SetupVA*.exe files.

**Renders** were made in a temporary folder and are not kept.

**Helper scripts** (scripts_archive/research_helpers/va/): html2text.py converts saved HTML to text with link targets;
pdfinfo.py lists page counts, hashes and metadata; render.py renders PDF pages to PNG with PyMuPDF; locate.py finds
pages by regex, used only to choose which pages to render. All were run with `-I`; the user site-packages path is
appended inside the scripts because PyMuPDF is installed there.
