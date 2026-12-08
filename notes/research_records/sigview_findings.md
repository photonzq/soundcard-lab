# SIGVIEW: survey findings, read on 7 December 2026

This record keeps the findings on SIGVIEW (SignalLab e.K.) that feed Section 20 of `../framework/framework_plan.md`.
Local copies of the sources are under `sources/sigview/` (not in the repository): the manual PDF in `manual_pdf/`, the
web pages in `html_pages/` and the archived download pages in `wayback_download/`.

## How the facts were sourced and how to read the citations

Most facts come from three places.

- **The user manual PDF**, https://sigview.com/SigviewUserManual.pdf. It has 279 pages and its title page reads
  "SIGVIEW v9.1.0". Its metadata says it was created 2026-09-18 by the HelpNDoc 8.7.0.500 help-authoring tool, author
  "SignalLab e.K.". Local copy: `sources/sigview/manual_pdf/SigviewUserManual.pdf`. It was read by rendering pages to
  PNG and looking at the images. Text search was used only to find pages, and it ran over all 279 pages, so every "not
  documented" below rests on a full-text search of the whole manual.
- **The website pages** listed at the end, read on the web and kept as local HTML copies so that the tables could be
  parsed cell by cell.
- **Internet Archive captures** of the download page, used only to date older releases, because the site's version
  history has no dates.

Manual citations are given as "Manual p. N, heading". The online help at https://sigview.com/help/ contains the same
topics, one page each. Only one of those pages was re-read online (DataAcquisitionOverview.html), and it matched the
PDF word for word on the device list.

Where the record adds its own reading rather than the source's, it says **Inference**. Where something could not be
checked at the source, it says **Unverified**.

---

## A. Who makes it, which version is current, and whether it is still developed

**Maker.** SignalLab e.K. holds the copyright on every page ("Copyright 2026 SignalLab e.K."). The About page
(https://sigview.com/about.htm, "About us") calls it "an independent software and engineering company based in
Germany".
- The legal disclosure (https://sigview.com/legal-disclosure.htm) gives the address as Karl-Abt Straße 5, 75173
  Pforzheim.
- The register entry is Amtsgericht Mannheim, HRA 708073.
- The owner is listed as "Inhaber/Owner", Goran Obradovic.
- No founding year or first-release year is stated on any page read.

**Current version and date.** The download page (https://sigview.com/download.htm) says "Download SIGVIEW v9.1 now
(147 MB)" and "(Released on Sep 20, 2026)". The installer is `sigview_setup.exe`.

**Release history.** The version-history page (https://sigview.com/version-history.htm, "Version history") lists every
release from v9.1 back to v2.0, each with its changes, but gives no dates. Some older installers can still be
downloaded from it (v8.2.2, v7.1.1, v6.2.3, v5.3.2, v4.3.0, v3.2.0 and v2.8.0).

Releases were dated from Internet Archive captures of the download page, using the CDX query for
`sigview.com/download.htm`. The table shows which version each capture offered. Only the v8.0.1 and later pages print a
release date; for the others the capture date is only a "no later than" date.

| Capture date | Version offered | Installer size | Release date printed on page |
|---|---|---|---|
| 2019-08-24 and 2019-11-13 | v4.2.0 | 20 MB | none |
| 2021-03-09 | v5.2.0 | 95 MB | none |
| 2021-04-27 | v5.3.0 | 95 MB | none |
| 2021-09-28 to 2022-01-21 | v5.3.2 | 95 MB | none |
| 2022-06-29 | v6.0.0 | 99 MB | none |
| 2023-05-30 | v6.2.2 | 110 MB | none |
| 2023-07-13 to 2024-03-18 | v6.2.3 | 110 MB | none |
| 2024-04-17 | v7.0.0 | 142 MB | none |
| 2024-06-24 | v7.0.1 | 142 MB | none |
| 2024-09-11 | v7.1.0 | 142 MB | none |
| 2025-02-05 | v7.1.1 | 142 MB | none |
| 2025-06-18 | v8.0.1 | 145 MB | "June 1, 2025" |
| 2025-09-11 and 2025-10-06 | v8.0.2 | 145 MB | "June 27, 2025" |
| 2025-11-13 | v8.1.0 | 146 MB | "October 26, 2025" |
| 2026-06-18 | v9.0 | 147 MB | "May 22, 2026" |
| live page | v9.1 | 147 MB | "Sep 20, 2026" |

No capture shows v8.2.x, so its release date is **unverified**.

**Milestones the version-history page states, without dates:**
- v2.0: "Support for multiple threads/cores", "Support for 24-bit multichannel sound card acquisition (DirectSound
  support)", "Support for professional ASIO sound card drivers", the sweep generator, and the SNR and THD instruments.
- v2.8.0: the "last 32-bit version".
- v3.0.0: "First 64-bit version (>2GB RAM can be used, improved performance)".
- v4.0.0: the STANDARD and PRO editions were introduced.
- v5.0.0: embedded Julia scripting (PRO).
- v7.0.0: Julia upgraded "from v1.6 to v1.10".
- v8.0.0: OpenGL-accelerated 3D and spectrogram graphics.
- v9.0: signal reports written by a large language model, and network streaming.
- v9.1: serial-port tools and A- and C-weighting for octave plots.

**Is it actively developed?** The source does not say so in words. **Inference:** it is. There were releases in May
2026 (v9.0) and September 2026 (v9.1), the PDF manual was built on 18 September 2026, and the order page promises free
v9.x minor updates and a free upgrade to any major version released within one year of purchase.

---

## B. Licence, editions, prices and trial

**Licence model.**
- The home page (https://sigview.com/, intro text) says SIGVIEW "is distributed as shareware, offering a 14-day fully
  functional trial".
- Manual p. 261, "Registration: Why?", says it "is not a free software" and may be used for evaluation "for a period of
  14 days".
- The download page says the trial is "the fully functional PRO version".
- The order page (https://sigview.com/order.htm) says "All licenses are perpetual licenses (no time-limitation, no
  subscription)".
- Each seat licence "allows installation on only one computer", and moving a licence to another computer is described
  as simple.
- The FAQ (https://sigview.com/faq.htm) says licences "are not hardware-locked".
- Registration uses three strings from the purchase email: user name, e-mail and registration key (Manual pp. 260–261,
  "Registration: How?").

**Commercial prices** (order page, "Commercial licenses"; all in US$):

| Licence | STANDARD | PRO |
|---|---|---|
| Single seat | 160.00 | 360.00 |
| 5-pack | 600.00 | 1360.00 |
| 10-pack | 800.00 | 1800.00 |
| Site | 1600.00 | 3500.00 |

**Educational prices** (order page, "Educational licenses"; US$, described as "up to 30% discount"):

| Licence | STANDARD | PRO |
|---|---|---|
| Single seat | 120.00 | 270.00 |
| 5-pack | 450.00 | 1000.00 |
| 10-pack | 580.00 | 1300.00 |
| Site | 1150.00 | 2600.00 |

Selected lecturers, students and researchers can also get "free or sponsored SIGVIEW PRO licenses".

**Other prices and terms on the order page.**
- A boxed CD costs an extra US$ 25.00, including shipping. CD delivery is included with site licences.
- Upgrading from STANDARD to PRO costs US$ 220.00 (single seat), 840.00 (5-pack), 1100.00 (10-pack) or 2100.00 (site).
- Upgrading from v8.x to v9.x is free. Licences for versions earlier than v8.x need a new licence.
- Premium support costs US$ 120.00, 200.00 or 480.00 for 1, 2 or 5 hours, currently shown at 60.00, 100.00 and 240.00
  (the home page calls this a "50% discount action").
- PRO includes 1 hour of support per order. STANDARD "generally" includes no technical support (FAQ).
- Payment is handled by FastSpring. Prices "may be subject to local taxes".

**What each edition contains** (https://sigview.com/versions.htm, "Differences between STANDARD and PRO Editions";
parsed cell by cell).
- **Both editions:** real-time display and analysis; "No limitations in signal length, sampling rate or number of
  signals processed in parallel"; file import and export; FFT; cross-spectral analysis; spectrogram and Time-FFT;
  generated signal reports; signal filtering; arithmetic; statistics; signal generator; command-line options; "Data
  acquisition from Microsoft Windows compatible sound cards (DirectSound and MME drivers are supported)"; a perpetual
  licence.
- **PRO only:** professional data-acquisition (DAQ) devices (NIDAQmx, Digilent/Measurement Computing, LabJack,
  Digiducer, "ASIO sound card drivers", generic serial port); Julia scripting; the Julia file-import framework; network
  streaming; the shock response spectrum (SRS); the 3D signal filter; order analysis; and 1 hour of premium support.

**Source code.**
- No page states that SIGVIEW's own source code is published.
- The EULA (https://sigview.com/eula.htm, clause 4 "Reverse Engineering") forbids attempts to "reverse compile, modify,
  translate or disassemble the Software". The licence granted is "personal, non-transferable and non-exclusive".
- The Julia-based custom tools that ship with SIGVIEW come "with full source code" that users can open and edit
  (Manual p. 134, "Custom Tools").
- The command-line batch examples ship as source in the installation's "Scripts" folder (Manual p. 215, "Examples").

---

## C. What it is built with, and which operating systems it runs on

- **Implementation language:** not stated on any page read; **unverified**. The manual being produced with HelpNDoc
  says nothing about the application itself.
- **Scripting:** embedded Julia, version 1.10 since v7.0.0. Python is reachable through PyCall, and the menu item
  "Scripts / Select Python…" switches Python versions (Manual p. 239). A precompiled Julia system image is optional;
  building it "may take up to 40 minutes" and it needs "approximately 700–800 MB" in `%LOCALAPPDATA%\Sigview\Julia`
  (Manual p. 222, "Creating System Image with common packages"). The script editor is an embedded Notepad++ (Manual
  p. 39, "Scripting" tab, `.\editor\notepad++.exe`).
- **Word size:** 64-bit only. The download page says "SIGVIEW supports only 64-bit operating systems". The last 32-bit
  version, v2.8.0, is offered as a ZIP and is no longer supported.
- **Operating systems:** the FAQ says "all 64-bit Microsoft Windows operating systems (Windows 11/10)". It also says
  SIGVIEW runs on Linux under Wine, except that compressed formats such as MP3 and WMA and "support for professional
  A/D cards is not yet included".
- **Windows on ARM:** v7.1.1 "Fixed installation problems on a new 'Windows on ARM' platform laptops" (version
  history). Whether this is a native ARM64 build or runs under emulation is **unverified**.
- **Graphics:** OpenGL for 3D and spectrogram views since v8.0.0.
- **Internal sample format:** "All signals are internally stored as 4-byte float values" (FAQ, size-limits answer). A
  16-million-sample FFT needs "at least 1GB RAM" (FAQ, requirements).

---

## D. Audio and data-acquisition input

**Windows audio interfaces.** The manual (p. 195, "Data Acquisition Overview"; online
https://sigview.com/help/DataAcquisitionOverview.html) lists three sound-card device types:
- "Windows compatible sound cards (up to 16-bit resolution, up to 2 channels, old-style drivers)". The How-To
  screenshot on p. 262 labels this device type "Sound card [Old-style Windows audio drivers (up to 2 channels,
  16-bit)]". **Inference:** this is the MME/WaveIn path, because versions.htm names "DirectSound and MME".
- "DirectSound compatible sound cards (maximal supported sound card resolution, typically 24-bit for professional sound
  cards, typically all available channels)".
- "ASIO sound card drivers (by Steinberg) for low-latency and high fidelity sound card recording". This is PRO only.

WASAPI (shared or exclusive), kernel streaming and WDM appear nowhere in the manual, the online overview, the FAQ, the
features page or the version history: not supported, or at least not documented.

The site is not consistent about drivers. The FAQ and the features page say "DirectSound and ASIO drivers are
supported", whereas versions.htm says "DirectSound and MME" for both editions and puts ASIO in the PRO-only DAQ row.

**Sample rates** (Manual p. 197, "Sample rate (samples/sec)").
- The combo box offers "some standard sampling rates" that are "not device-specific". A "Custom" button accepts any
  rate.
- "some sound cards will simply report that they support any sampling rate… Those will simply try to simulate the
  sampling rate on a driver level".
- SIGVIEW picks "the next possible sample rate" and shows the actual rate in the status bar.
- No list of rates and no maximum are given.
- An optional integer decimation is available; the manual's example is 44100 Hz with ratio 100 giving 441 Hz
  (pp. 197–198).

**Bit depth and scaling.**
- Old-style drivers: up to 16-bit. DirectSound: the card's own resolution, "typically 24-bit". ASIO: no resolution
  stated.
- Without calibration, sound-card values span "-32767 to 32767 due to its 16-bit depth" (Manual p. 199,
  "Calibration").
- Digiducer devices read as plain sound cards deliver raw values "either in a 24-bit integer range or within a range of
  [-1 to 1]" (Manual p. 209). Which driver gives which range is not stated.

**Channels.** The user enters either a channel count or an explicit list such as "1,4,7" (the list works only if the
device supports it). Channels are always numbered from 1 (Manual p. 197, "Channels"). There is no channel limit for
sound cards beyond "typically all available channels".

**Block-based acquisition** (Manual pp. 196–197). Data are fetched in blocks of "Block length" samples, and every
analysis window attached to the acquisition processes "the last acquired signal block". The dialog shows the refresh
rate $f_s/N$, for example 4000 Hz / 1000 samples = 4.00/s on p. 196, and 22050 / 4096 = 5.38/s on p. 262. There are
four recording modes:
- timed (acquire N seconds, then stop);
- continuous, keeping the last N seconds in memory as a ring buffer;
- continuous, keeping only the last block;
- single block.

**Supported DAQ hardware** (all PRO; Manual pp. 195 and 202–209):
- **National Instruments, through NI-DAQmx.** Measurement types: Voltage, IEPE Force, IEPE Velocity, Acceleration,
  Microphone, and Voltage with excitation. Each maps to a DAQmx call, for example `daqmxcreateaivoltagechan`. Settings
  include input range, excitation source and value, sensitivity, "Max SPL … dB (re 20 µPa)", bridge type, remove DC
  offset, and per-channel overrides.
- **Digilent / Measurement Computing, through the Universal Library**, 12/16/24-bit voltage input with "Automatic
  calibration" to volts. The block length must be a multiple of the device packet size: 64 for the 1208LS and MiniLAB
  1008, 31 for the 1208FS and 1608FS, 62 for the 1616FS.
- **LabJack U3 and U6**, and **LabJack T4, T7 and T8** through the LJM library. Single-ended or differential inputs;
  the T7 accepts an external digital trigger.
- **Digilent / Data Translation DT9837**: four 24-bit IEPE inputs plus a tachometer on channel 5 reporting RPM,
  "Maximal sample rate is 52.7kHz per input channel".
- **Digiducer USB accelerometers and signal conditioners.** These use the Windows sound-card driver, and the PRO
  "Digiducer" device type applies the device's sensitivity automatically. The manual adds: "It is highly recommended
  to turn off any 'signal enhancements' available in Windows".
- **Generic serial port (RS-232/USB):** Julia tools for input and output, added in v9.1 (Manual p. 157).
- "Other device types may also be supported in custom SIGVIEW versions."

**Files it reads** (Manual pp. 51–53 and 57–58, "File Formats" and "File Loader Plugin Framework"; FAQ):
- WAV at 8, 16, 24 or 32 bit, including compressed WAV if the codec is installed; WAV files up to 4 GB since v5.2.0.
- MP3, WMA and ASF through Microsoft DirectShow codecs.
- AIF/AIFC/AIFF and AU/SND through DirectX (Windows Media Player required).
- ASCII/CSV separated by tabs, commas or semicolons, with an X column and N channels.
- Raw binary as 8-bit signed or unsigned, 16-bit signed or unsigned, or 32-bit float, one channel per file.
- EDF, including annotations.
- HDF5, with a dialog to pick datasets.
- SIGVIEW's own `.SIG` logging files.
- Values pasted from the clipboard.
- PRO only, through the Julia plug-ins: MATLAB .mat, FLAC, NumPy .npy/.npz, Julia .jld2, UFF/UNV dataset 58, and GDF
  1.x/2.x. A plug-in can load up to 256 channels from one file.

**Network and plug-in inputs.**
- A Network Receiver window takes a stream from a remote SIGVIEW (PRO; Manual pp. 45–51;
  https://sigview.com/help/Networksignalstreaming.html).
- Julia "Signal source windows" call `update()` every `getUpdateIntervalMSec()` milliseconds to insert data "from the
  outside, for example from DAQ devices or signal files" (Manual p. 228).
- Julia "Source instrument windows" feed external values in as instruments (v9.0).
- A "File" driver simulates acquisition from a 16-bit signed binary file (Manual p. 199, "Using 'File' driver").

**Lost buffers and gaps.**
- For sound-card or DAQ acquisition, no detection or reporting of lost blocks, overruns or gaps is documented on any
  page read.
- The only mention is in the v5.3.0 notes: "Improved buffering for data acquisition to reduce data loss under high
  load".
- The FAQ answer "Real-time analysis drops frames or the display lags" blames insufficient CPU time. It suggests fewer
  windows, a larger block size, a smaller FFT, or logging to file. It does not say whether input samples are lost.
- The logger "will always" save "input data blocks… completely" (Manual p. 210).
- The software "external trigger" between acquisition windows can be off by "up to 1 block in length" (Manual p. 198).
- By contrast, the network sender does count dropped frames: "older frames are dropped… The number of dropped frames
  is shown in the sender's per-client statistics" (Manual p. 49, "Performance notes"). The serial input tool shows byte
  and sample counters (Manual p. 159).

---

## E. Feature checklist

**E1. Oscilloscope with trigger, and measurements on the trace: partly.**
- There is no named oscilloscope mode. The acquisition window shows the latest block live. Acquisition triggers (Manual
  p. 198, "Start recording after trigger") offer:
  - trigger channel and threshold in % of full scale (default 50%);
  - types "Signal level", "Absolute signal level", "Rising edge", "Falling edge" and "External trigger" (a software
    trigger from another window);
  - pre- or post-trigger offset of up to one block length;
  - "Re-Arm trigger after each recording" with a "Max Re-Arm Count", and "Reuse the original window after Re-Arming",
    which only works with single-block acquisition.
- **Inference:** re-arm plus reusing the window behaves like a scope's repeated "normal" trigger, but the manual does
  not describe it as one.
- A persistence display fades old traces (Manual p. 29, "Persistence signal display").
- Trace measurements are "instruments" (Manual pp. 185–187, "Instruments, Types"): RMS, and "RMS – normalized", which
  subtracts the mean first; "Crest factor"; "Peak-to-Peak"; maximum, minimum, mean, median, standard deviation,
  quantile, skewness, kurtosis; "Zero-crossing rate"; "Dominant frequency", taken from an averaged spectrum computed
  internally.
- Pressing SPACE shows a "Fast Statistics Report" over the trace (Manual p. 134).

**E2. Spectrum analysis: yes for averaged FFT, octave bands and spectrograms; partly for zoom FFT.**
- **Windows** (Manual p. 78, "Apply window"): Hann, Hamming, Blackman, Triangle, Tukey, Kaiser, Flat top,
  Blackman-Harris, Nuttall, Gaussian, Exponential, and "Rectangle" (no window).
- **Averaging** (Manual pp. 76–78): split into N overlapping segments (defaults 10 segments, 25% overlap), optionally
  "Average complex spectra"; "Average last X spectra" for live input; an Averager window with linear or exponential
  averaging and optional averaging in dB (p. 97); peak and min hold.
- **Zero padding:** never, optimal, next power of 2, or 2×, 4× or 8×.
- **Outputs:** magnitude, power, PSD, phase, real part or imaginary part, in dB or dBFS with a user-set full scale.
  Spectra can be smoothed, and Siegel's peak-significance test is available at 95% or 99%.
- **Fractional-octave bands** (Manual pp. 121–124, "Octave Plots" and "Custom filter bank plot"): 1/1, 1/3, 1/6, 1/9
  and 1/12 octave, "implemented using a Custom Filter bank plot, rather than FFT-based methods", with a claim of
  "compliance with… ISO 266". The band definitions are editable `.flb` files. A- and C-weighting can be applied (since
  v9.1). **Inference:** ISO 266 only sets preferred frequencies; no IEC 61260 filter class is claimed. The signal-report
  JSON lists the 1/1-octave bands from 22–44 Hz up to 11360–22720 Hz, and "30 bands from 22.4 Hz to 22390 Hz" for 1/3
  octave (Manual p. 154).
- **Zoom FFT:** not documented as a function; "Zoom-FFT" appears only as advice inside a report prompt (p. 258).
- **Analysis at chosen frequencies:** partly. The "Value at (with marker)" instrument monitors the FFT at a chosen
  frequency (p. 185), and "RMS of a frequency range" integrates over a band. Harmonic cursors show ×2, ×3 and so on,
  and sideband cursors show offsets (p. 10). "Segmented FFT" runs on selected segments with an FFT length up to 512K
  samples and overlap of 25%, 50%, 75% or none (p. 108).
- **Spectrogram and waterfall:** yes. "Time-FFT" draws a 3D waterfall and there is a spectrogram view (Manual p. 164,
  "Time-FFT/Spectrogram"), plus a spectrogram contour plot and the CWT.

**E3. Frequency counter, voltmeter and sound level meter: partly.**
- **Frequency counter:** no dedicated period-counting counter. The nearest tools are "Maximum position
  (interpolated)", which estimates a peak frequency "with precision, better than the frequency resolution of the
  spectrum" (p. 186); "Dominant frequency"; and "Zero-crossing rate".
- **True-RMS voltmeter:** the RMS instrument combined with a calibration to volts, with dB display. RMS can also be
  restricted to a frequency range.
- **Sound level meter:** the "Overall dB (weighted)" instrument gives "overall sound pressure values weighted with
  standard A, C, or Z curves… internally based on the 1/1 Octave plot values". The manual warns these "may not match the
  values calculated by a sound pressure level meter. In order to achieve that, you would have to calibrate SIGVIEW
  first" (pp. 185–186). FFT presets with A- or C-weighting exist (p. 75). No Fast, Slow or Impulse time weighting, no
  Leq, and no IEC 61672 class are documented.

**E4. Signal generator: partly.**
- The generator (Manual pp. 113–114, "Signal Generator"; https://sigview.com/help/SignalGenerator.html) offers sine,
  cosine, step ("square wave"), white noise, pink noise, sawtooth, triangular, constant, Gaussian noise, exponential
  noise, and a linear or exponential sweep. Parameters are sampling rate, length in seconds or samples, minimum and
  maximum amplitude, frequency, and sweep start and end.
- It creates a signal window. It is heard through "Play & navigate / Play signal (with sound)", optionally looped, on
  the default or a chosen audio device (Manual pp. 21 and 39). Playback works in blocks: SIGVIEW "will play the visible
  part… move 4096 samples further, play the next block".
- **Not documented:** simultaneous playback and recording with sample-locked capture, output to DAQ analogue outputs,
  multitone or periodic noise, maximum-length sequences, modulation or bursts, tones locked to an FFT bin, dither, and
  J-test signals.
- **Arbitrary waveforms:** only indirectly, through a file, the Signal Calculator, or a Julia signal-source script
  (p. 228).

**E5. Distortion and noise measurements: partly.**
- **THD and THD+N** are instruments that report in dB (p. 186). THD is defined as "the ratio of the sum of the powers
  of all harmonic components to the power of the fundamental". The number of harmonics, the bandwidth and the notch
  method are not stated (**unverified**). The JSON report gives `thd` and `thd_n` in percent (p. 154).
- **Harmonic levels:** instruments for 2× to 10× the dominant frequency (p. 187); a "Harmonics Instruments" tool giving
  the maximum plus the 2×–5× harmonics (p. 152); "Marker with harmonics at…".
- **SNR:** an instrument that estimates the noise floor "using an iterative sigma-clipping method"; the SNR is "the
  difference between the strongest spectral peak and this estimated noise floor", "capped at approximately 138 dB"
  (p. 186). **Inference:** this is a peak-to-per-bin ratio, so it depends on FFT length; it is not an IEEE 1241-style
  SNR.
- **Not documented:** SINAD, ENOB, dynamic range, intermodulation (SMPTE, DIN, CCIF, DFD, MD, DIM), multitone TD+N,
  distortion against frequency or level, and crosstalk. **Inference:** "Instrument values over time" could trend THD
  across a stepped recording, and "Relative spectrum (dBr)" between two channels could serve for crosstalk, but neither
  is documented for these uses.

**E6. Frequency and impulse response: partly.**
- The Signal Calculator provides "FRF magnitude", "FRF phase", "Cross-coherence" (0…1), "Cross gain", "Phase shift"
  (−180° to +180°) and "Relative spectrum (dBr)" (Manual pp. 101–105;
  https://sigview.com/help/FrequencyResponseFunctionFRF.html).
- FRF magnitude is computed "from the cross-spectral relationship between input and output and the autospectrum of the
  input". **Inference:** an H1 estimator.
- The default FRF window is Exponential. Averaging is recommended "for repeated impact or random-excitation
  measurements", and there is a "Hammer Impact Test" How-To (p. 276).
- **Not documented:** log-sweep impulse response, stepped sine, MLS, minimum phase, group delay, fractional-octave
  smoothing (smoothing is a moving average of N points), decay or cumulative-spectral-decay views, clock-drift
  correction, and loopback calibration.
- The How-To "Use Custom Filter Curve for Better Measurement Results" (pp. 261–263) records the sound card with nothing
  connected, averages the spectrum, and saves it as a "Magnitude values filter" to subtract. **Inference:** that
  measures idle noise, not a loopback transfer function.
- "Align signals" estimates the delay between channels by cross-correlation and shifts them (p. 134).

**E7. Impedance, component values and Thiele–Small parameters: not documented.** No hits for impedance or Thiele in the
manual.

**E8. Acoustic correction and room acoustics: partly for microphone correction and calibration; no for the rest.**
- **Microphone correction:** custom filter curves in `.flt` files come in three types: ABS_SUB (magnitude values),
  DB_ADD (relative dB) and ABS_MUL (relative factor). The manual suggests using SIGVIEW "to calculate your microphone
  characteristic response curve, save it as a filter, and subtract from a spectrum" (Manual pp. 117–118). The dBr
  function also mentions "compensating for known microphone or sensor characteristics" (p. 102). The NI-DAQmx
  "Microphone" channel type takes a sensitivity setting.
- **SPL calibration:** only the generic calibration file, which supports RMS or peak and dB or linear (pp. 199–201).
  No acoustic-calibrator workflow is documented.
- **Not documented:** ISO 3382 room parameters, STI, equaliser design and directivity. A polar-plot tool exists only as
  a plot type.

**E9. Calibration, recording, export, automation and simulation.**
- **Calibration in physical units: yes.** A six-step dialog (Manual pp. 199–201): record a known level, enter the
  recorded level as RMS or peak and as dB or linear, enter the true level, a unit label and an offset. Example:
  0.025 V/g. A second example converts m/s² to g with factor 0.101972. "default.cal" means no conversion. "Automatic
  calibration" works only for Universal Library devices.
- **Recording to disk: yes** (Manual pp. 209–211, "Logging Signal Data to File"). Files are named
  `<prefix>_<YYYYMMDD>_<HHMMSS>.SIG` and contain "32-bit binary float format without any header information". A sidecar
  `.TXT` in Windows INI format holds `SampleRate`, `XAxisFrom` and `FirstSampleTime` (seconds since 1.1.1970). The
  maximum file size is 2047 MB. A "Keep only the last … files" option gives a file-based ring buffer. Recording can stop
  automatically after at most 604800 s. Logging can also be triggered by an instrument alarm.
- **Offline analysis of files: yes.**
- **Export and import of results: yes.** WAV as 16-bit integer or 32-bit float, only for integer sampling rates;
  ASCII/CSV with X/Y or Y only; raw binary; 3D data as XYZ triples or as a matrix; BMP or EMF images, and the
  clipboard; a semicolon-separated CSV of all instrument values; a JSON "signal metrics" file; "Save as filter curve".
- **Automation: yes, by command line only** (Manual pp. 211–218; https://sigview.com/help/Functions.html). Calling
  `SIGVIEW.exe <action> <parameters>` hands the command to an instance that is already running. Actions: `-loadsws`,
  `-hide`, `-show`, `-closeall`, `-daqstart`, `-daqstop`, `-daqreset`, `-reset`, `-resetall`, `-playnotone`,
  `-playwithtone`, `-playstop`, `-zoomout`, `-zoomin`, `-savewav16`, `-savewav32`, `-saveascii`, `-save3dasciixyz`,
  `-save3dasciimatrix`, `-savebitmap`, `-getvalue` (prints an instrument value to stdout), `-extractvaluestocsv`,
  `-savesignalmetrics`, `-playinloop`, `-playfast`, `-autovolume`, `-recstart`, `-recstop`, `-closeapp`, `-waitms`,
  `-help`. `-waitms` has "jitter of up to 100ms" (p. 215); the example on p. 218 calls it "-sleepms" and says "~20 ms"
  fluctuations are normal, an inconsistency in the manual. There is also a Batch File Script Generator (p. 64), Julia
  scripting, and "Execute application" on an instrument alarm, which passes the value as an argument (p. 190). No
  COM/ActiveX, DLL or socket control API is documented; the streaming socket carries data only, not commands.
- **Simulated or synthetic input: yes:** the File driver, the generator, Julia signal-source scripts, and playback at
  real-time speed or "as fast as possible".
- **Uncertainty estimates: no.** Only Siegel's 95%/99% test for spectral peaks exists (p. 79).
- **Pulse-height spectrum: no.** Partial substitutes are amplitude histograms (p. 108) and peak detection with "Peak
  count" and "Average peak distance" (pp. 115 and 186).

**E10. Other features relevant to a measurement program.**
- **Analysis chain.** Windows are linked into "a functional block sequence" and children recompute whenever a parent
  updates. This is shown and edited in the Control Window, which acts as a block diagram (Manual p. 6, "Basic
  Concepts"). Chains can be saved as workspaces (SWS/SWSD) or tools (SWT).
- **Signal Calculator** (p. 80; p. 104 screenshot): arithmetic and maths functions, cross spectrum, cross-correlation
  (not normalised, one-sided; p. 101), coherence, cross gain, phase shift, inverse FFT, convolution, FRF, complex FFT,
  relative spectrum, "Smooth with…", and order-domain conversion (PRO).
- **Filters:** FFT filter; IIR filters (Bessel, Butterworth or Chebyshev; bandstop, bandpass, lowpass or highpass;
  settable order and ripple; "Reset filter after each processed block", p. 91); the 3D time-frequency filter (PRO);
  custom filter curves.
- **Other tools:** autocorrelation, resampling, DC removal, detrend, peak removal, integrate and differentiate, signal
  averager, time-synchronous averaging through re-armed triggers, order analysis forward and inverse (PRO, p. 127), SRS
  (PRO), cepstrum (p. 138), envelope by Hilbert or local-maximum methods (p. 141), instantaneous frequency by Hilbert
  (p. 143), CWT and wavelet denoising (PRO), damping by the half-power method (p. 141), tachometer-to-RPM, Shannon
  entropy, spectral centroid and flatness, scatter and orbit plots, Bode and polar plots, box and violin plots.
- **Long-term logging and alarms:** instrument logging works like a paper-tape recorder (p. 191); "Instrument values
  over time" (p. 131); alarm ranges trigger actions (play a sound, run an external program, save the parent windows'
  data, or start pending "Log data in file" recordings, with a rate limit; pp. 188–190). Included helpers are
  `Logger.exe`, and `ULDigital.exe` for Measurement Computing digital outputs.
- **Network streaming** (PRO, pp. 45–51); see section F.
- **Speech-to-text** with Whisper (PRO, p. 156).
- **Signal reports written by a large language model** (pp. 245–260). The metrics and a prompt "are sent together to
  the LLM service you have configured": three named commercial services or a custom self-hosted endpoint. The API key
  is stored in Windows Credential Manager; there are 13 analysis modes, and the output is an HTML page.
  **Inference:** this sends measurement data off the machine.

---

## F. Native file formats, export formats and scripting or plug-in interfaces

**Native formats and how well each is documented:**
- **Workspace (`.SWS`)** is "a plain text file with a structure similar to Windows *.INI files". It is editable, for
  example by setting `FileName=choose` or `#1` placeholders. Only the general structure is described; there is no full
  key reference.
- **`.SWSD`** "is essentially a ZIP archive containing an SWS file and additional DAT files". The DAT format is not
  documented, and the SWS inside "must not be edited manually" (Manual p. 61).
- **Tools (`.SWT`)** have the same structure, with an optional `ToolCategory=` key (p. 64).
- **Logging files** are documented: `.SIG` is headerless float32, with an INI `.TXT` sidecar.
- **Filter curves (`.flt`)** are documented: header lines `Type=` and `Frequency=` (for example CENTER), a `########`
  line, then tab-separated frequency/value pairs.
- **Filter banks (`.flb`)** are documented: rows of `from;to;label`, plus settings lines `#X_LABEL`, `#Y_LABEL`,
  `#FULL_SCALE` and `#LINEAR_VALUES`, with at least 4 filters (p. 124).
- **WAV custom chunk:** SIGVIEW stores axes, signal time, zoom, annotations and similar in it. The binary layout is not
  documented (p. 52).
- **Calibration files (`.cal`):** format not documented.
- **Signal-report JSON** is documented. Schema `{"name": "sigview.signal_report_payload", "version": "0.1.0"}`, with a
  `file` object and a `metrics` array of types "value", "value distribution", "octave values" and "highest peaks". The
  manual says `window_title` "is stable across SIGVIEW versions" (pp. 153–154).
- **SVST streaming protocol** is fully documented for third parties (pp. 49–51): TCP, little-endian, the sender acts as
  server and receivers connect as clients; a 10-byte header (magic "SVST", version, currently 1; WindowType, 1 = signal,
  2 = instrument, others reserved; uint32 payload size); float32 samples; default port 9770. A 4096-sample frame is
  about 16 KB, and "block rates of 100 frames per second and higher are achievable" on a LAN.

**Scripting and plug-ins.**
- **Julia script window types** (Manual pp. 218–241), with their entry points: signal windows,
  `process(input_windows, output_signal)`; custom display windows; signal source windows, `update()` and
  `getUpdateIntervalMSec()`; instrument windows; source instrument windows. Optional entry points are
  `getCustomActions`/`customAction`, `toolName`, and `changesInputWindows`. The FAQ says there are three window types;
  the manual lists five.
- **File-loader plug-ins** are `.jl` files with `getPluginName()`, `getFileExtensions()`, `getFileTypeDescription()`
  and `loadFile(filePath)`. They live in `<install>\scripts\plugins\` or `%APPDATA%\Sigview\Plugins\FileLoaders\`
  (pp. 57 and 239). Only loading is documented, although the v9.0 history says plug-ins can "load and save".
- **Python** is reachable through PyCall.
- **No C, C++ or .NET SDK, DLL plug-in interface or COM interface is documented.**

---

## Pages and documents read (all on 7 December 2026)

**Website:** https://sigview.com/ (home); https://sigview.com/features.htm; https://sigview.com/versions.htm;
https://sigview.com/order.htm; https://sigview.com/version-history.htm; https://sigview.com/download.htm;
https://sigview.com/faq.htm; https://sigview.com/about.htm; https://sigview.com/legal-disclosure.htm;
https://sigview.com/services.htm; https://sigview.com/eula.htm; https://sigview.com/help/ (table of contents of the
online help); https://sigview.com/help/DataAcquisitionOverview.html. references.htm and videos_images.htm were also
downloaded but not used.

**Manual** (https://sigview.com/SigviewUserManual.pdf, v9.1.0, 279 pp.). Pages rendered and read: 1, 6, 10, 21, 29,
39, 45, 48, 49, 51–53, 57, 58, 61, 64, 75–80, 91, 97, 100–105, 108, 113–115, 117, 118, 121–124, 127, 131, 134, 138,
141–143, 152–154, 156, 157, 164, 184–203, 205, 207, 209–215, 218, 222, 227, 228, 239, 245, 249, 260–263. The full text
of all 279 pages was searched to locate pages and to support the negative findings.

**Internet Archive:** CDX query http://web.archive.org/cdx/search/cdx?url=sigview.com/download.htm&output=json, and
`id_` captures of http://sigview.com/download.htm at 20190824162121, 20191113022047, 20210309192533, 20210427010434,
20210928110257, 20211019061720, 20220121170021, 20220629115518, 20230530115149, 20230713072937, 20231130112521,
20240318112348, 20240417223357, 20240624005049, 20240911233603, 20250205034421, 20250618181314, 20250911155914,
20251006014822, 20251113090138 and 20260618050126. Some 2024 captures could not be fetched because the archive refused
the connection; those versions are dated from neighbouring captures.

The installer was not downloaded or run.
