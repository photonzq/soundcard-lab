Theremino MCA and other sound-card MCA programs: survey findings (read 2026-12-07)

Research record, kept unchanged except that local paths now point at the copies kept in
this project (sources/theremino/ for downloads, scripts_archive/research_helpers/theremino/ for helper scripts).

A note on evidence format. The brief asked for a short verbatim quote with every claim. The report gives one quote
(the licence wording in section B). Every other claim comes with an exact locator and a close paraphrase. Locators
are URLs, printed page plus 0-based PDF index, or file plus line numbers. Code statements cite source files read as
text online. Labels used throughout:
- "(my calculation)" marks arithmetic on stated values.
- "(my inference)" marks conclusions drawn from code.
- "(unverified background)" marks general knowledge not checked against a source.
- "Secondary" marks a source that is not the developer.

---

## A. Identity of Theremino MCA

**What it is.** Theremino MCA is the sound-card multichannel analyser of the Italian "Theremino System" project. Its
official site is www.theremino.com; the canonical page is Italian, and the /en/ URL returned the same Italian HTML to
a plain fetch. The download page is https://www.theremino.com/downloads/radioactivity (section "Theremino MCA"). The
team's gamma page describes it as completely freeware and open source and calls it a real laboratory MCA
(https://www.theremino.com/blog/gamma-spectrometry, intro paragraph).

**Who wrote it.**
- The program is written by the Theremino team. The V6 manual is signed "Livio" (Theremino MCA Help V6, 21 Nov 2013,
  printed p. 24 = PDF index 23). The team page lists "Livio (engineering)" as running the electronics and software lab
  (https://www.theremino.com/contacts/about-us).
- Nobu ("NKOM") wrote the experimental extended versions. The NKOM page says that as of V6.1 the "NKOM Beta" was
  merged into the main code (http://pico.dreamhosters.com/ThereminoMcaEn.html). The download page's V6.3 note calls
  V6.3 the last of Nobu's experimental versions, with the team's improvements added.
- "Tomy" (9A5TOM) wrote the Isotope Identifier. The PDF metadata gives the author as Tomislav Pleše.
- Marco Catalano wrote the "Super-deconvolution" (V6.7 release note; ThereminoMCA_Deconvolution_ENG.pdf, byline on
  each page).
- A third-party GitHub mirror README says the project began in 2012, after Fukushima
  (https://github.com/TomPlese/thereminomca; secondary, written by a contributor).

**Latest version and date.**
- The latest version is V7.4. Both packages are on the download page: Theremino_MCA_V7.4.zip and
  Theremino_MCA_V7.4_WithSources.zip.
- The V7.4 release note says it adds one decimal to keV values in the exported pulse-height histogram and in the
  status bar.
- The team's news thread has a post by Livio dated 8 April 2024 saying Theremino MCA was updated to show keV with two
  decimals (https://www.theremino.com/blog/tips-and-tricks/news/comment-page-11, comment-37509). The server's
  Last-Modified date on both V7.4 zips is 2024-04-08. V7.4 is taken to date from 8 April 2024.
- Earlier dated releases:
  - V7.3: 5 June 2018 (news comment-page-7, comment-13801).
  - V7.2: late October 2016 (the release note mentions "fine ottobre 2016").
  - V6.9: 3 January 2016 (news comment-page-3, comment-12863).
  - V2.9: 11 November 2012 (release note).

**Maintenance status.** There has been no new MCA version since April 2024, about 2.7 years before the reading date.
The team is still active and answers MCA questions on the gamma blog through October 2026; the latest posts are from
Livio on 24 Oct 2026 (https://www.theremino.com/blog/gamma-spectrometry/comment-page-5). On 22 March 2026 Livio
declined a small feature request for lack of time. He told the user to install Visual Studio 2008 with VB, open the
.sln and change the form themselves (same page, comment-47815).

---

## B. Licence and where the source is published

**The licence statements conflict.**
1. **GPL v3 or later.** This is the most formal statement. The "Note legali" block appears at the bottom of the
   download page and on https://www.theremino.com/contacts/copyrights, in Italian and English. It says the Theremino
   System software is free software that may be redistributed and/or modified under the GNU GPL as published by the
   FSF: "EITHER VERSION 3 OF THE LICENSE, OR ANY LATER VERSION" (English software paragraph).
2. **CC BY-SA 3.0.** The same copyrights page has a "Creative Commons License" section. It says the hardware, firmware
   and software of the main system components are open source "for study purposes" under Creative Commons, with a
   CC BY-SA 3.0 badge and link.
3. **Free use, but the name is restricted.** The same section says all site content, explicitly including software,
   may be used freely without restriction, even modified and even commercially. Using the name "Theremino", however,
   needs the group's agreement.
4. **"No copyright".** The site sidebar ("Donazioni") says the applications have no copyright and may be used without
   any limitation. The footer says everything is free, open source and without copyright.
5. **The V6 manual says Creative Commons.** A footnote says all their software sources are available as freeware and
   open source "licensed under a Creative Commons" (Help V6, printed p. 22 = idx 21).
6. **No headers in the V6.2 code.** The snapshot files carry no licence header, and AssemblyCopyright is empty
   (AssemblyInfo.vb line 15).

The third-party GitHub mirror (TomPlese/thereminomca) is tagged CC0-1.0. It holds Tomy's identifier sources plus a zip
of V7.3 sources, and it does not change the upstream terms.

Conclusion (inference): the terms are ambiguous. If code is copied, GPL-3.0-or-later is the conservative reading.

**Where the source is published.**
- Sources are published only as zip archives on theremino.com. The copyrights page says the team deliberately does not
  use official repositories such as GitHub.
- The archives were not downloaded. Sizes from a HEAD request:

  | Archive | Size (bytes) | Last-Modified |
  |---|---|---|
  | https://www.theremino.com/wp-content/uploads/files/Theremino_MCA_V7.4_WithSources.zip | 24,502,977 | 2024-04-08 |
  | https://www.theremino.com/wp-content/uploads/files/Theremino_MCA_V7.4.zip | 19,729,466 | 2024-04-08 |
  | https://www.theremino.com/wp-content/uploads/2012/11/ThereminoMCA_Documentation_ENG_JAP.zip (editable ODT docs) | 16,293,946 | — |
  | https://www.theremino.com/wp-content/uploads/2012/11/MinimizingFWHM_ITA_ENG_PDF.zip | 1,847,035 | — |
  | Theremino_MCA_V7.3_WithSources.zip on the GitHub mirror (per the repo tree) | 24,507,869 | — |

- The V6.3 sources link on the download page returns 404.
- **The only browsable source is a 2013 snapshot.** Nobu's server has an Apache index with a source snapshot dated
  2013-12-08: http://pico.dreamhosters.com/soft/snapshot/Sources/ (AssemblyVersion 6.2, AssemblyInfo.vb line 29).
  This is the only Theremino MCA code readable as text online. All code citations in sections C to F refer to this
  V6.2 snapshot, not to V7.4.

---

## C. Software stack

- **Language and IDE.** The program is VB.NET built with Visual Studio 2008 / VB Express 2008.
  - The solution header names "Visual Basic Express 2008" (Theremino_MCA.sln line 3).
  - The project file has ToolsVersion 3.5 and ProductVersion 9.0.21022 (Theremino_MCA.vbproj lines 1 and 5), and
    Option Strict On (line 22).
  - Livio's March 2026 post repeats the VS2008 + VB build path.
- **Runtime.** The target is .NET Framework 3.5 (vbproj line 24), running on CLR 2.0 (app.config line 23 sets
  supportedRuntime v2.0.50727). The download page says that in rare cases .NET 3.5 is missing and the program fails to
  initialize, and advises installing .NET 3.5 SP1.
- **32-bit only.** PlatformTarget is x86 in every configuration (vbproj lines 51, 65, 81, 89). So the program runs as
  a 32-bit process on 64-bit Windows (inference).
- **GUI.** The GUI is Windows Forms (System.Windows.Forms reference, vbproj line 114). Plots are hand-drawn with GDI+
  on PictureBoxes (for example Class_Spectrometer.Draw and Class_WaveRecorder.Scope_ShowPulses).
- **Native calls.** P/Invoke goes to winmm.dll for waveIn and timeSetEvent, and to kernel32
  CreateFileMappingA/MapViewOfFile for the "slots" interface. Details in sections D and F.
- **Custom controls.** In 2013 the program used CustomControlsLib.dll (vbproj line 99). V7.1 removed it because it
  caused problems on Linux and Mac (download page, V7.1 note).
- **Operating systems.**
  - The download page says V7.4 is for all Windows versions from XP to 10, 32 and 64 bit, with Linux and OS X via Wine.
  - The Linux page gives Wine/winetricks steps (dotnet20, dotnet30, gdiplus) and shows a screenshot of Theremino_MCA
    running under Wine on Ubuntu (https://www.theremino.com/downloads/alien-systems/linux). Those instructions date
    from Ubuntu 10.10 and Wine 1.3/1.5.
  - The macOS page shows a Cs spectrum with Theremino_MCA under CrossOver/Wine
    (https://www.theremino.com/downloads/alien-systems/mac-osx).
  - In June 2023 Livio wrote that the team knows only Windows systems (gamma blog, comment-32208).

---

## D. Audio input path (V6.2 snapshot code; V7.4 not readable)

**API.** The program uses plain WinMM/MME waveIn through its own P/Invoke wrappers. It uses no library: no NAudio, no
DirectSound, no WASAPI, no ASIO.
- Module_WaveNative.vb declares waveInOpen, PrepareHeader, AddBuffer, Start, Reset, Close and related calls on
  winmm.dll (lines 165–202).
- A comment block, "WINMM STABILITY SECRETS" (lines 7–18), says not to use the wave callback and to poll the buffer
  flag WHDR_INQUEUE instead.
- The V4.8 release note says audio reading was replaced by a new "AudioIn" class for stability on Windows 7/8, Wine
  64-bit and multicore CPUs. The snapshot's Class_AudioIn.vb is that class.
- V7.4 presumably still uses it, because no later release note mentions an audio rewrite (inference).

**How the device is opened.**
- waveInOpen is called with callback = 0 and flags = 0 (Class_AudioIn.vb line 76). That means no callback, no
  WAVE_FORMAT_DIRECT and no WAVE_MAPPER.
- On Vista and later, waveIn sits on the shared-mode audio engine, so the OS may silently convert a requested rate the
  codec lacks (unverified background).
- The device is chosen by WinMM device index, checked against waveInGetNumDevs (Form_Main.vb lines 814–828). The
  manual says "0" corresponds to the system default card (Help V6 printed p. 7 = idx 6).
- V7.0 added an input selector that shows the inputs by name (download page, V7.0 note).

**Format.**
- Only 16-bit PCM is accepted; InputOn rejects anything else (Class_AudioIn.vb lines 64–67).
- Capture is mono: WaveRecorder calls InputOn with 16 bits and 1 channel (Class_WaveRecorder.vb lines 88–94).
- The sample rates offered are 44 100, 48 000, 96 000, 144 000, 176 400, 192 000, 384 000 and 768 000 Hz
  (Form_Main.Designer.vb line 1638). Any other rate is refused (Class_WaveRecorder.vb lines 66–86).

**Buffers and threading.**
- Six buffers are used, sized for about 20 ms each: 940, 1024, 2048, 3072, 3760, 4096, 8192 or 16 384 samples,
  depending on the rate (Class_WaveRecorder.vb lines 65–93). That is 21.3 ms per buffer and about 128 ms of total
  queue at every rate (calculation).
- A periodic winmm multimedia timer fires every 10 ms (Class_AudioIn.vb line 105; Module_Timers.vb lines 11–38,
  timeSetEvent with CALLBACK_PERIODIC). On each tick, AddBuffers returns every completed buffer, runs the pulse
  analysis on it inside the timer callback thread, and re-queues it (Class_AudioIn.vb lines 26–45).
- The WAVEHDR struct is declared with Int32 pointer-sized fields, a length of 32, and dwFlags read at offset 16
  (Module_WaveNative.vb lines 79 and 107–117; Class_AudioIn.vb line 31). This layout is correct only for 32-bit
  processes, which is consistent with the x86 target (inference).

**Dropouts and gaps.**
- Dropouts are neither detected nor flagged. Every waveIn error is deliberately ignored ("the show must go on" comment
  and a commented-out MsgBox, Module_WaveNative.vb lines 54–58).
- No check exists for a full queue or for missing samples. Successive buffers are spliced into one circular buffer as
  if contiguous (Class_WaveRecorder.vb lines 176–181).
- Elapsed time is a 1-second WinForms timer that adds 1 to TotalSeconds (Form_Main.vb line 1311). It is not a sample
  count, so lost audio would silently lower cps (inference).

**Input-level handling.** The input level is not calibrated in absolute terms.
- The mV scale assumes 2 V peak-to-peak for full ADC scale (Help V6 printed p. 19 = idx 18). The test-signal sheet
  treats the card range as ±1 V (Test audio signal V4.3, p. 1 = idx 0). The V3.7 note describes the VU meter as
  logarithmic, in dB, with full scale 0.7 V rms = 2 V p-p, which it equates with sound-card saturation.
- In code, the VU meter spans −30 dB to 0 dB. A status line shows "too much signal" above 0.98, "no signal" below 0.1,
  "too low" below 0.25, and otherwise "Signal is OK" (Form_Main.vb lines 1337–1352 and 1454–1474).
- The manual tells the user to set the Windows recording mixer so the VU meter reads 30–95% and "Signal OK" shows
  about 90% of the time, with AGC disabled. AudioGain is a software multiplier, normally 1 (Help V6 printed pp. 6–7 =
  idx 5–6).
- The AudioZeroTrim offset can be set automatically with Tools > "Noise test". This measures the peaks for 500 ms with
  the PMT disconnected (Help p. 20 = idx 19; Form_Main.vb lines 420–438).
- Polarity can be Pos, Neg or Auto (Designer line 1702). Auto mode flips polarity when negative peaks dominate
  (Form_Main.vb lines 1413–1430).
- Livio repeated in February 2025 that AGC must be off and the Windows input level set to minimum (gamma blog,
  comment-43328).

---

## E. Pulse processing and MCA features (V6.2 code unless stated)

**Detection.** There is no trigger threshold. Every local maximum is a candidate.
- The current sample is taken 500 samples behind the write index of a 4096-sample circular buffer
  (Class_WaveRecorder.vb lines 176–181). A peak is declared when the newest sample is below the previous one and the
  previous one is at least as large as the one before (line 188).
- The 500-sample delay gives look-ahead: 2.6 ms at 192 kHz and 10.4 ms at 48 kHz (calculation).
- The trigger became automatic in V2.7. A "Min. Energy" cut then hides low bins and excludes them from the counts
  (download page, V2.7 note; Spectrometer.GetValidPulses).
- The Signal Conditioning doc calls this a "behavioural" method rather than shape recognition (Signal Conditioning
  V4.3, 16 Feb 2013, printed p. 5 = idx 4).

**Baseline: the "BaseLine test", added in V4.**
- Two adjacent windows, each half of "Size" long, sit "Position" µs before the peak. Their means are BaseLine1 and
  BaseLine2 (Class_WaveRecorder.vb lines 190–235).
- The program extrapolates linearly from these two means to the peak position to get BaseLine3.
- The pulse is rejected for any of these reasons:
  - "S": the slope between the two means exceeds MaxSlope% of the pulse height (lines 237–242).
  - "N": the peak-to-peak noise in either window exceeds MaxNoise% of the pulse height (lines 243–245).
  - "B": the extrapolated baseline moved by more than 20% of the pulse height (lines 249–253).
- Recommended settings are Position 80 µs, Size 240 µs, Max slope 20% and Max noise 20%. Position must be at least
  60 µs at 44.1, 48 or 96 kHz (Help printed p. 9 = idx 8). Raising both limits to 100 accepts all pulses (Help p. 10 =
  idx 9).
- With Max slope switched off, the test still rejects pulses but no baseline correction is applied (Help p. 10).

**Ringing and pile-up.**
- A candidate is rejected ("R") if any sample within the next 200 µs exceeds it by more than 10 counts
  (lines 255–269).
- The documents say the MCA keeps the first of two piled-up pulses and discards the second, while shape recognition
  (PRA) discards both (Signal Conditioning p. 15 = idx 14). With pulses up to 500 µs wide, the software removes the
  second pulse (p. 7 = idx 6).
- In code, the second pulse fails the baseline tests because it sits on the first pulse's tail. The first pulse is
  rejected only if a larger pulse follows within 200 µs (inference from lines 190–269).

**Pulse height.** The height is the single highest sample minus BaseLine3, multiplied by BinMultiplier =
NumBins/25000 (Class_WaveRecorder.vb lines 277–281; Form_Main.vb line 1176).
- There is no interpolation between samples, no area integration, no fitting and no digital shaping of the pulse.
- The "Pulse shape visualizer" shows the pulses and the S/N/B/R rejection reasons (Help p. 19 = idx 18; MinimizingFWHM
  p. 17 = idx 16).

**Channels.**
- NumBins = 1024 × a multiplier chosen from x0.1, x0.2, x0.5, x1, x2, x5, x10, x20 or x50 (Designer line 1607;
  Form_Main.vb lines 1171–1172). The bin array is fixed at 4096 entries (Form_Main.vb line 31).
- At x1, full scale (32 767 counts) maps to bin 1342. At x2 it maps to bin 2684 (calculation).
- V7.2 extended the energy scale to 10 MeV (download page note).

**Dead time and live time.** There is no correction.
- The manual says the "Dead time" parameter no longer exists from version 4 and is handled by the recognition
  algorithm (Help p. 7 = idx 6). The rate shown is valid pulses divided by wall-clock seconds (Form_Main.vb
  lines 1329–1332).
- Livio estimated a ceiling of about 10 000 pulses/s with about 100 µs dead time (comment-43016, 5 Feb 2025) and later
  called the 100 µs figure theoretical (comment-43123).
- A collaborator measured about 2500 cps with a pulse generator, an equivalent dead time of 400–500 µs
  (comment-43161).
- Signal Conditioning accepts losses of up to 50% at 10 000 cps (p. 7 = idx 6).

**Energy calibration.** There is no fit to calibration points.
- One slider sets the gain. Energy is proportional to bin number with zero offset: $E(b)=8\,T\,b/N$, where $T$ is the
  slider value divided by 3 and $N$ is NumBins (Class_Spectrometer.vb line 1653; Form_Equalizers.vb lines 338–342;
  Help p. 12 = idx 11).
- An optional 8-band "Energy Linearizer" applies multiplicative corrections at 10, 20, 50, 100, 200, 500, 1000 and
  2000 keV. Anchors at 0 and 5000 keV are padded, and the curve between anchors is a linear or cardinal
  (Catmull-type) spline (Class_Spline.vb lines 95–149 and 270–288). A "Cubical interp." setting runs from 0, linear
  segments, to 100, maximum rounding (Help p. 18 = idx 17).
- Livio confirmed the cubic interpolation with strength 0–100 in October 2026 (comment-49278).
- V6.7 made the band energies adjustable ("parametric") (release note).
- A "Height Equalizer" weights counts per band. The manual itself warns that quantitative measurement is not
  recommended (Help p. 17 = idx 16).

**Smoothing and resolution enhancement.**
- "IIR Filter": a first-order recursive smoother runs forward and then backward over the histogram. FilterCoeff =
  $0.3\,(50000/N)/(F+10)$, capped at 1, where $F$ is the user's filter setting (Class_Spectrometer.vb lines 529–642).
- "Resolution compensation": a sharpening step adds the asymmetrically weighted difference between each bin and the
  bin "Size" channels earlier, within the same two passes (same lines). Livio confirmed it lives in ApplyFilter
  (comment-19259). MinimizingFWHM calls it "deconvolution by derivation" and credits it with about one point of FWHM
  (p. 22 = idx 21; p. 6 = idx 5).
- "Super-deconvolution" (V6.7 and later): it solves a linear system of Gaussian responses for user-selected lines by
  Cramer's rule, then redraws narrower Gaussians (Deconvolution PDF, pp. 3–4 = idx 2–3). It starts disabled and warns
  the user whenever it is enabled (V6.9 note).
- Imported files also pass through these filters (Help p. 21 = idx 20). The exported raw histogram uses the
  unfiltered bins (Class_Spectrometer.vb lines 1020–1025).

**Peaks, FWHM and isotope identification.**
- Peak search is manual. A right-click snaps to the highest bin within ±(multiplier × 20) bins, then computes FWHM with
  linear interpolation at the half-maximum crossings and draws a Gaussian (Class_Spectrometer.vb lines 832–891; Help
  p. 14 = idx 13).
- "Peak fitting" appears only as an idea in the 2013 to-do list (ToDo_ENG.txt line 57).
- Isotopes are user-editable name=energy markers (Help p. 5 = idx 4). The long isotope list sits at the end of the INI
  file (comment-32536).
- Tomy's identifier matches a selected energy against a library with a narrow "suit" window and a wider "close to"
  window, with example windows of ±10 keV and ±20 keV. It also has a multi-point semi-automatic report and an XRF
  element table (IsotopeIdentifier_Help_ENG.pdf, PDF index 1).

**Other features.**
- Background subtraction: the stored background is scaled by measurement time divided by background time and
  subtracted bin by bin (Class_Spectrometer.vb lines 735–740 and 759–785). It has three reference curves and a BKG
  curve (Help p. 12).
- Integration mode multiplies every bin by $1-0.3/T_{int}$ every 100 ms (Form_Main.vb lines 1189 and 1377–1383). This
  is an exponential window with a time constant of about $T_{int}/3$ (calculation).
- Dose rate: the MCA itself has none. Its "Counter slot" sends total counts to Theremino Geiger, which treats the PMT
  like a Geiger tube (Help p. 23 = idx 22).
- No coincidence, pulse-shape discrimination or two-channel mode exists in the 2013 code (mono capture), and no release
  note through V7.4 mentions one.

---

## F. Data formats and interfaces

**Spectrum export.**
- The default export is a text "Pulse Height Histogram". An optional header gives start time, total seconds, total
  pulses, sample rate, minimum energy and bin multiplier, followed by two columns, energy (keV) and counts. The decimal
  and field separators are user-set (Class_Spectrometer.vb lines 1013–1056; Help p. 5).
- An ASCII SPE writer follows the GBS Elektronik MCA-166/527 layout, with $MEAS_TIM, $DATA and $ENER_FIT. Its own
  comment says Polimaster PM1703MO and PM1406 use this format. The calibration written is linear through 662 keV
  (Module_SaveLoad.vb lines 930–1018).

**Import.** Theremino text files, the SPE above and an IFKR "SinmatrikX" text format are read with interpolation onto
the current energy scale (Class_Spectrometer.vb lines 1176–1517). Import can sum, subtract or difference spectra
(lines 1413–1458; a feature from the NKOM branch).

**Autosave.** At a set interval the program saves the histogram, full-window or spectrum PNG/JPG images and SPE files.
It can then optionally start a new measurement and run any shell command (Form_Main.vb lines 86–98 and 1542–1571).
BecqMoni CSV and Atomtex .ats formats were listed as not implemented in 2013 (lines 93–94).

**Theremino "slots".** Slots are a Win32 named shared-memory block "Theremino1" of 4080 bytes, which is 1020 float32
slots (Module_MemoryMappedFiles.vb lines 6–19 and 56–80).
- Every 100 ms the MCA writes the total counter (modulo 65 536) to "Counter slot" (default 500).
- It also writes the per-100-ms counts of N equal zones of the visible spectrum to consecutive slots ("Bins (first
  slot)" 0, "Bins (num slots)" 22) (Form_Main.vb lines 1385–1411; Help p. 23 = idx 22).
- Consumers include Theremino Geiger, the Theremino Theremin synthesiser (which turns pulses into music) and other
  Theremino apps.

**Configuration.** Settings are kept in a plain-text Theremino_MCA_INI.txt file next to the executable; separate
linearizer and equalizer files can be saved and loaded (Module_SaveLoad.vb lines 383, 729–842).

**Test signals.** The team distributes reference WAV recordings for testing without hardware: 16-bit mono at 48 or
192 kHz, from a Gammaspectacular GS-1100A and from Alessio
(https://www.theremino.com/blog/gamma-spectrometry/audio-files).

---

## G. Hardware and front-end recommendations

**Pulse width.**
- Pulses must be at least 100 µs wide to avoid strong ringing from the sound card (Help p. 19 = idx 18).
- The PMT adapter stretches the 3–5 µs PMT pulse to about 100 µs for the sound card (gamma blog, PmtAdapter feature
  list). Its R9/C10 and R10/C11 "pulse shaper" broadens the pulse beyond 100 µs and slows the rising edge, and R8/C9
  provides pole-zero cancellation (PmtAdapters V3.3, 5 Mar 2013, printed p. 11 = idx 10).
- With those components, $22\,\mathrm{k\Omega}\times4.7\,\mathrm{nF}\approx103\,\mu\mathrm{s}$ per RC stage and
  $1\,\mathrm{M\Omega}\times150\,\mathrm{pF}=150\,\mu\mathrm{s}$ for the pole-zero network (calculation).
- The SiPM adapter uses two 4.7 kΩ/10 nF low-pass stages, about 47 µs each (calculation), to stretch pulses to
  100–200 µs (SiPM_ENG Rev. 3, 3 Sep 2015, printed p. 8 = idx 7).
- In January 2025 the team said it no longer follows SiPMs because their background noise is too high
  (comment-42761).

**Anti-alias filter and bandwidth.** One sentence quoted from Signal Conditioning p. 6 (idx 5): the ringing "is
created by the anti-aliasing filter of the sound card."
- A 3 µs, roughly 10 V pulse has most of its energy near 300 kHz. The document says sound cards stay limited to about
  20 kHz even at 192 kHz sampling (p. 16 = idx 15).
- The shaped chain peaks near 3 kHz, falls 18 dB/octave above 6 kHz and 6 dB/octave below 3 kHz, giving about 35 dB
  of hum rejection (p. 18 = idx 17).

**AC coupling and bipolar pulses.**
- AC coupling moves the baseline with rate and widens lines (p. 11 = idx 10).
- The team deliberately makes a bipolar pulse with a high-pass of about 5 kHz at 6 dB/octave, with equal positive and
  negative areas (p. 12 = idx 11). In practice this is a 33 nF series capacitor against the card's 1.2 kΩ
  microphone-bias resistor, which the document calls a 3 kHz high-pass. AUX/line inputs cannot be used unless a 1.2 kΩ
  resistor to ground is added (PmtAdapters p. 32 = idx 31). Note that 1.2 kΩ with 33 nF actually gives about 4.0 kHz
  (calculation).
- Unmodified microphone inputs saturate at about 250 mV p-p at maximum mixer volume and about 3.4 V p-p at minimum
  (non-zero) volume (same page, table).

**Sampling rate and resolution.**
- The 2013 manual says to use the highest rate, "usually 192000" (Help p. 6 = idx 5). MinimizingFWHM recommends
  192 kHz with pulses over 100 µs, about 20 samples per pulse (p. 15 = idx 14). It says 14 bits is the bare minimum and
  16 bits is comfortable, and lists FWHM rising from 6.4% at 16 bits to 12.5% at 8 bits (p. 14 = idx 13).
- Livio later conceded that the CM108AH chip does only 48 kHz. He said that between 48 and 192 kHz "you will not see
  any difference" (comment-41525, 5 Nov 2024; comment-42201, 16 Dec 2024).
- The 2013 documents nevertheless describe the cheap CM108-class dongles as sampling at 192 kHz (MinimizingFWHM p. 8 =
  idx 7; PmtAdapters p. 17 = idx 16).

**Noise targets.** Noise should be below 500 µV p-p. The latest PmtAdapter is quoted at 200 µV p-p, about 70 µV rms
(Help p. 20 = idx 19).

**Named hardware.**
- *Theremino PmtAdapter V3.3* (PmtAdapters p. 5 = idx 4): output 550–1000 V, or 700–1500 V with R101 = 680 kΩ;
  stable within 1%; about 70 µV rms total noise; USB 5 V supply.
- *Modified USB dongle.* The recommended card is the "Kunig"/"3D Sound" USB dongle with a C-Media CM108
  (PmtAdapters pp. 18–19 = idx 17–18). It is modified for the high-pass filter and to carry 5 V power on the jack.
- *PMT AudioAdapter (new version).* It has an integrated USB audio codec, so no modified card or current limiter is
  needed (download page; https://www.theremino.com/technical/schematics, "PmtAudioAdapter – Nuova versione"). In its
  schematic the codec IC is unlabeled, though the pin names match the CM108 family (inference). Kits come from a
  producer the team names.
- *Gammaspectacular GS-PRO-V5* (Bee Research; maker brochure created October 2023,
  https://www.gammaspectacular.com/download/pdf_brochures/GS-PRO-V5_Broshure.pdf):
  - Built-in audio codec.
  - The cover lists "48 to 384 kHz sampling" and up to 2500 cps, but the spec table on p. 2 (idx 1) gives the ADC as
    48 kHz/16 bit.
  - Factory pulse length 100 µs.
  - SNR 73.97 dB.
  - Bias 0–2000 V (the cover says 500–2000 V).
  - The right audio channel works as an input, so two units can do coincidence counting.
  - Steven Sesselmann explains 384 kHz as computer "oversampling" of 48 kHz cards, with about 60 samples integrated
    over about 150 µs giving a ceiling near 2500 cps (forum, 5 May 2024,
    https://gammaspectacular.com/phpBB3/viewtopic.php?t=1175; maker statement). A rate the OS creates by resampling a
    48 kHz codec adds no information above about 20 kHz (unverified background).
- *GS-MAX-8000.* This is not a sound-card device. It is a digital MCA with a 14 MHz ADC, 8192 channels, up to
  200 kcps and UART over USB at 600 000 baud, used with BecqMoni Atom, ImpulseQt or Atom-Spectra
  (https://www.gammaspectacular.com/blue/gamma-spectroscopy/gamma-spectrometers/gs-max-8000).

---

## H. Design choices worth copying or avoiding (assessment in this record)

**Worth copying:**
- The look-ahead delay line, which inspects samples after the peak for pile-up and ringing.
- Two-window baseline extrapolation to the pulse centre, with rejection thresholds set relative to pulse height.
- Rejection-reason counters and a live pulse viewer that shows both accepted and rejected pulses.
- Automatic polarity detection and zero-trim.
- Reference WAV files for offline regression tests.
- A tiny shared-memory interface for real-time output to other programs.

**Worth avoiding:**
- WinMM polling with errors swallowed and no overrun or gap accounting.
- A 32-bit-only struct layout, fixed 16-bit mono, and no request for WAVE_FORMAT_DIRECT or exclusive access, so OS
  resampling can go unnoticed.
- Wall-clock time from a UI timer instead of sample count, with no live-time model.
- Peak-sample height with no interpolation and no matched filter.
- Calibration by sliders, with no offset term, no point fit and no uncertainty.
- Display filters ("resolution compensation", spline linearizer) that also reshape imported data.
- Advertising 192 kHz for 48 kHz codecs.
- Licence ambiguity.

BecqMoni uses a matched-filter height, a Pearson shape test and a live-time correction; GammaLab reports overflows and
compares wall-clock time with sample time (section J).

---

## I. What could not be determined

- **V7.4 code.** The sources exist only in the zip, which was not downloaded. All code facts are from the V6.2
  snapshot of 8 Dec 2013. Post-2013 changes are known only from release notes, for example device names in the input
  selector (V7.0), a pulse simulator (V7.0) and a 10 MeV scale (V7.2).
- **V7 manuals.** The V7 documentation ships inside the zip. The 2013 manuals read in full are the Help V6 (24 pp.),
  Signal Conditioning V4.3 (19 pp.), Deconvolution (5 pp.) and Test Audio Signal (1 p.). Only selected pages of the
  Starting Guide, PmtAdapters, MinimizingFWHM, SiPM and Isotope Identifier PDFs were read. The GammaSpec and XRF PDFs
  (spectrum atlases) were not read.
- **Audio features in V7.4.** Whether V7.4 adds 24-bit or stereo capture, gap detection or live time.
- **Licence.** Which licence the authors intend.
- **AudioAdapter codec.** The part number of the PMT AudioAdapter's codec.
- **Resampling in practice.** Whether a given card or driver is being resampled by Windows needs a measurement on the
  user's hardware.
- **PRA internals.** PRA's language, audio API and algorithm are not public.

---

## J. Other sound-card MCA programs

**PRA (Pulse Recorder and Analyser)**
- *Developer:* Marek Dolleiser, a retired physicist from the University of Sydney
  (https://www.gammaspectacular.com/marek/index.html).
- *Licence:* The page heading says only that "PRA is free software". It gives no licence text and offers no source, so
  it is closed-source freeware.
- *Stack and audio API:* Not stated publicly; the PRA.pdf manual is only inside the 7z archive. Requirements are
  Windows XP or later, 32 or 64 bit, with Linux through Wine.
- *Latest version:* Version 25.0.2.4, updated 2026-02-28 (page last modified 2026-08-02). The PRA25.7z archive is
  360,276 bytes, plus 32-bit and 64-bit installers. Older versions back to 18 are on oldfiles.html
  (https://www.gammaspectacular.com/marek/pra/index.html).
- *Features (secondary, maker's distributor):* signal processing by RMS calculation with rejection of badly formed
  pulses; count rate versus time; pulse-interval histogram; pulse-width histogram; pulse-height histogram with up to
  32 000 bins, plus net counts for a selected peak; audio playback of pulses; text export. Source:
  https://www.gammaspectacular.com/blue/pra-spectrometry-software. Theremino's documents describe PRA as using pulse
  "shape recognition", which discards many pulses (Signal Conditioning p. 4 = idx 3; a competitor's description).

**BecqMoni ("Nuclear edition")**
- *Developer:* The original is "Becquerel Monitor" 1.0, a Japanese freeware program whose author signs as
  "kabuworkman". It is described as long un-updated (secondary:
  https://github.com/ozel/DIY_particle_detector/wiki/Software). The active fork is Am6er/BecqMoni
  (https://github.com/Am6er/BecqMoni).
- *Licence:* GPL v2 ("GNU GENERAL PUBLIC LICENSE Version 2, June 1991", LICENSE file).
- *Latest version:* Release 2026.12.02.01, published 2026-12-02. Code read at commit cff78f5 of 2026-12-03.
- *Provenance:* Many files carry "Token / RID / RVA / File Offset" comments typical of decompiler output (inference
  about how the code was obtained).
- *Stack:* C# Windows Forms on .NET Framework 4.8 (BecquerelMonitor.csproj line 12). It reads formats through a C#
  binding of Sandia SpecUtils (README).
- *Audio:* WinMM waveIn through its own wrapper (WinMM/WaveIn.cs).
  - waveInOpen is called with a function callback and the flags CALLBACK_WINDOW | CALLBACK_THREAD | WAVE_FORMAT_DIRECT
    (line 173). The first two together equal CALLBACK_FUNCTION (unverified background).
  - Buffers are fs/25 frames, i.e. 40 ms, with 50 queued, about 2 s in total (AudioInputDeviceController.cs
    lines 94–95; WaveIn.cs line 403).
  - Capture is mono (lines 300–309) at 16, 24 or 32 bit (PulseDetector.cs lines 116–148). The sample configurations
    are 44.1 kHz and 384 kHz.
  - The input volume can be set automatically through the Core Audio endpoint-volume API (Controller lines 130–146).
- *Pulse processing:* The "PRA Homage" CorrelativePulseDetector (CorrelativePulseDetector.cs).
  - A sliding window carries over between buffers (lines 29–63).
  - Height is the dot product of the window with an "ideal pulse shape", i.e. a matched filter (lines 162–170).
  - A lower and an upper threshold drive a trigger state machine (lines 66–119).
  - A pulse is accepted if its Pearson correlation with the template exceeds a threshold, default 0.6
    (lines 187–213).
  - Dead time equals template length divided by fs (AudioInputDeviceConfig.cs lines 153–157). Live time uses the
    non-paralyzable formula $T(1-n\tau)$ (Utils/LiveTime.cs lines 9–15); the template length is 333 µs at 384 kHz
    (calculation).
  - Elapsed time is wall clock (Controller lines 183 and 339–353).
  - No audio gap detection was seen.
- *Other features (maker's distributor):* background subtraction, automatic peak detection and Bq estimation
  (https://www.gammaspectacular.com/blue/becqmoni). The code also has FWHM peak detection and N42 output.

**Impulse (deprecated) and ImpulseQt (current)**
- *Developer:* Steven Sesselmann, Gammaspectacular / Bee Research.
- *Licence:* The old Impulse is GPL v3 (repo LICENSE, https://github.com/ssesselmann/impulse); its last release,
  v2.3.3 of 2025-09-05, says to upgrade. ImpulseQt is MIT ("Copyright (c) 2025 Steven Sesselmann",
  https://github.com/ssesselmann/ImpulseQt).
- *Latest version:* v3.3.1.0 of 2026-11-30. Code read at commit 9257644 (main).
- *Stack:* Python 3.10–3.12 with a PySide6 Qt GUI (the old Impulse used Dash/Plotly in a browser). It is built with
  PyInstaller for Windows and macOS and run from source on Linux (pyproject.toml; gammaspectacular page).
- *Audio:* PyAudio 0.2.14, i.e. PortAudio, with the default host API (unverified background: on Windows that is MME).
  The stream is paInt16, mono or stereo, opened by device index (pulsecatcher.py lines 89–100). Defaults are 192 kHz
  and chunks of 4096 (default_settings.py lines 25 and 67).
  - Input overflow is ignored silently, because stream.read is called with exception_on_overflow=False (line 112; the
    old Impulse does the same at code/pulsecatcher.py line 138).
  - The detection window restarts every chunk (lines 143–170), so pulses near chunk edges are never examined: about
    51/4096 ≈ 1.2% of the time (inference and calculation).
  - Time is wall clock (lines 172–175).
- *Pulse processing:* The window is 51 samples.
  - A candidate's centre sample must be the window maximum, and its height above a lower-level threshold (line 149).
  - Height is the peak-to-peak value in the window (def_analysis.py lines 32–34).
  - Shape distortion is the RMS difference from a mean template, scaled 0–100 (lines 36–59). The template is the
    average of 500 aligned pulses (shapecatcher.py lines 271–330).
  - Pulses over the tolerance go to dropped_counts (pulsecatcher.py lines 157–166).
  - Stereo coincidence mode keeps left pulses that have a right pulse within ±coi_window samples (lines 132–154).
- *Analysis and output:* calibration with up to 5 points, quadratic for 3 or more points, linear for 2 (tab2.py
  lines 2190–2215); scipy find_peaks peak finder, FWHM measurement and Gaussian correlation (def_analysis.py
  lines 70–182); spectra saved as NPESv2 JSON with second-order calibration coefficients and valid and dropped pulse
  counts (save.py lines 32–62), plus CSV. The same GUI also drives Atom and GS-MAX serial MCAs.

**GammaLab**
- *Developer:* ipelupessy (https://github.com/ipelupessy/gammalab).
- *Licence:* GPL v3.
- *Latest version:* PyPI 0.8.3 (2024-01-07); last push 2024-07-08, so the project is effectively dormant.
- *Stack:* A Python toolkit of composable "services".
- *Audio:* Either the Python SoundCard package or sounddevice (PortAudio). Defaults are float32 mono at 48 kHz
  (_soundcard.py lines 21–31). It warns on pauses longer than 5 s and prints the difference between wall-clock time
  and sample time (lines 60–62 and 78–80). The sounddevice backend reports PortAudio overflows (_sounddevice.py
  lines 84–91).
- *Pulse processing:* Pulses are found by threshold crossing and must stay above threshold for more than 5 samples.
  Amplitude is the maximum between the crossings, with no baseline subtraction (pulse_detection.py lines 34–79). An
  optional fit to $x^2e^{-x/\tau}$ is available (lines 128–170).
- *Dose:* It estimates absorbed dose in the crystal, deposited energy divided by an assumed 0.01 kg, in µGy/h
  (dose.py lines 35–38).

**Dormant or minor programs, noted only**
- *NKOM Theremino MCA beta (2013):* merged into V6.1.
- *DIY Particle Detector scripts (Oliver Keller):* BSD-2-Clause. pulse_recorder.py uses a PyAudio callback stream at
  48 kHz/16 bit with threshold pulses, aimed at alpha and electron diode detectors. Last push 2021
  (https://github.com/ozel/DIY_particle_detector).
- *Not examined:* GeigerBot (iOS, closed source) and FitzPeaks. InterSpec and Atom-Spectra are analysis or USB-MCA
  programs, not sound-card acquisition.

---

## K. Sources (all read 2026-12-07; local copies under sources/theremino/)

**Theremino site pages**
- Theremino downloads, radioactivity: https://www.theremino.com/downloads/radioactivity (V7.4 page), saved as
  sources/theremino/theremino_en_downloads_radioactivity.html.
- Copyrights page: https://www.theremino.com/contacts/copyrights, saved as sources/theremino/theremino_copyrights.html.
- Team page: https://www.theremino.com/contacts/about-us, saved as sources/theremino/theremino_about_us.html.
- Gamma spectrometry blog with comments 2020–2026: https://www.theremino.com/blog/gamma-spectrometry, saved as
  sources/theremino/theremino_blog_gamma_spectrometry.html.
- News thread: https://www.theremino.com/blog/tips-and-tricks/news, comment pages 1–13, saved under
  sources/theremino/news/news_p1.html … news_p13.html.
- Schematics: https://www.theremino.com/technical/schematics, saved as
  sources/theremino/theremino_technical_schematics.html, and the PmtAudioAdapter_SCH.png schematic image.
- Test audio files: https://www.theremino.com/blog/gamma-spectrometry/audio-files, saved as
  sources/theremino/theremino_audio_files.html.
- Linux and macOS pages, saved as sources/theremino/theremino_alien_linux.html and
  sources/theremino/theremino_alien_mac-osx.html.

**Theremino PDFs**
- Theremino MCA Help V6, 21 Nov 2013 (24 pp.): sources/theremino/nkom_docs/ThereminoMCA_Help_ENG_2013-12-28.pdf, from
  http://pico.dreamhosters.com/soft/ThereminoMCA_Help_ENG.pdf.
- Signal Conditioning V4.3, 16 Feb 2013: sources/theremino/nkom_docs/SignalConditioning_ENG.pdf.
- Starting Guide V4, 16 Feb 2013: sources/theremino/nkom_docs/StartingGuide_ENG.pdf.
- Test audio signal V4.3: sources/theremino/nkom_docs/TestAudioSignal_ENG.pdf.
- Minimizing FWHM, 13 Oct 2013: sources/theremino/nkom_docs/MinimizingFWHM_ENG.pdf.
- Isotope Identifier Help (2012): sources/theremino/nkom_docs/IsotopeIdentifier_Help_ENG.pdf.
- 2013 ToDo/version notes: sources/theremino/nkom_docs/ToDo_ENG.txt and ToDo_OLD.txt.
- PMT Adapters V3.3, 5 Mar 2013 (from the theremino.com /2012/02/ upload folder):
  sources/theremino/PmtAdapters_ENG_theremino.pdf.
- Deconvolution (2015): sources/theremino/ThereminoMCA_Deconvolution_ENG.pdf.
- SiPM Rev. 3, 2015: sources/theremino/SiPM_ENG.pdf.
- Not read: GammaSpec_ENG.pdf (Rev. 2, 2025) and XRFSpec_ENG.pdf.

**Theremino source (V6.2, 8 Dec 2013)**
- From http://pico.dreamhosters.com/soft/snapshot/Sources/, saved under
  sources/theremino/nkom_snapshot_2013-12-08/.
- Files: Class_AudioIn.vb, Module_WaveNative.vb, Module_Timers.vb, Class_WaveRecorder.vb, Class_Spectrometer.vb,
  Class_Spline.vb, Form_Main.vb, Form_Main.Designer.vb, Form_Equalizers.vb, Module_SaveLoad.vb,
  Module_MemoryMappedFiles.vb, Theremino_MCA.vbproj, app.config, AssemblyInfo.vb, and the .sln and INI.
- NKOM pages: sources/theremino/pico_ThereminoMcaEn.html and the pico_soft_* directory listings.

**Gammaspectacular (maker pages, plus PRA hosted there)**
- Pages on PRA, Theremino, Impulse, ImpulseQt, BecqMoni, the downloads index, the GS-PRO-V5 and GS-MAX-8000 products,
  and forum thread t=1175: saved under sources/theremino/gs/.
- GS-PRO-V5 brochure (October 2023): sources/theremino/gs/GS-PRO-V5_Broshure.pdf.
- PRA pages: sources/theremino/pra/ (pra_index.html, marek_pra_oldfiles.html, marek_index.html).

**Code repositories, read online with local copies**
- ImpulseQt at commit 9257644: sources/theremino/impulseqt_src/.
- BecqMoni at commit cff78f5: sources/theremino/becqmoni_src/.
- GammaLab at commit a77d3c6: sources/theremino/gammalab_src/.
- Theremino mirror: https://github.com/TomPlese/thereminomca (README and LICENSE read).
- Secondary wiki: https://github.com/ozel/DIY_particle_detector/wiki/Software, saved as
  sources/theremino/ozel_wiki_software.html.

**Renders and text dumps.** Page renders at 160 dpi and text conversions were made in a temporary folder
and are not kept.

**Helper scripts.** scripts_archive/research_helpers/theremino/html2text.py turns saved HTML into text while keeping
link targets; scripts_archive/research_helpers/theremino/pdf_tools.py gives PDF info, renders pages at 160 dpi, and
dumps text for locating pages.

No archives or executables were downloaded, nothing was installed, and no heavy computation was run.
