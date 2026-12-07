ARTA, STEPS and LIMP (ARTALABS, Ivo Mateljan): survey findings, read 2026-12-07

The developer's site is confirmed as https://www.artalabs.hr/ (also https://artalabs.hr/), and it is still online today. I read every claim below in the developer's own material: the website, the three 1.9.8 manuals, application notes, the developer's papers, and archived copies of his pages. I rendered all PDF pages at 160 dpi and read them as images. Citations give the printed page and the 0-based PDF index as "p. N [idx N−1]"; in all three 1.9.8 manuals, PDF index = printed page − 1. Items marked "(inference)" or "(unverified background)" are mine, not the developer's. The short source tags (W1, M1, A1 and so on) are defined in section I.

---

## A. Identity

**Name.** ARTA is read as "Audio Real Time Analysis" (W1). In 2005 the site added "…and also as Art for Audio" (A8). The suite has three executables. ARTA does impulse-response, real-time spectrum and frequency-response work. STEPS does stepped-sine frequency response and harmonic distortion. LIMP does loudspeaker impedance and Thiele–Small parameters (W1).

**Developer.** Ivo Mateljan, trading as ARTALABS in Kaštel Lukšić, Croatia (W1). Earlier he was at the "Electroacoustic Laboratory, Faculty of electrical engineering Split, Croatia" (A8). The original home page was http://www.fesb.hr/~mateljan/arta/ (archived 2005–2011; A8–A10). AN8 still points there.

**Latest versions.** ARTA, STEPS and LIMP are all at 1.9.8.
- All three manuals carry "Version 1.9.8" and "December, 2024" on the title page (M1 p. 1 [idx 0]; M2 p. 1 [idx 0]; M3 p. 1 [idx 0]).
- The release dates conflict across the developer's own pages:
  - The home page says "December, 8, 2024; … ARTA software version 1.9.8 is published as freeware" (W1, W3).
  - An archived copy of the download page from 11 Dec 2024 says "Current version 1.9.8 is published on December, 9, 2024." (A7).
  - The current download page says "Current version 1.9.8 is published on December, 16, 2024." (W2).
  - The home page also says "Program ArtaSetup198.exe refreshed for freeware install of program LIMP." (W1, dated 16 Dec 2024).
- The server's Last-Modified header (headers only; I did not download the installer) gives 16 Dec 2024 18:20 GMT for ArtaSetup198.exe (11,841,171 bytes) and 7 Dec 2024 for the three PDF manuals.
- 1.9.8 has no published change list; only the freeware notice appears (W3).
- Earlier releases from the news page (W3):
  - 1.9.7, 5 Dec 2023
  - 1.9.6, 2 Feb 2023
  - 1.9.5, 20 Sep 2022
  - 1.9.4, 30 Jun 2021
  - 1.9.3, 12 Nov 2019
  - 1.9.2, 17 Apr 2019
  - 1.9.0, 6 Jan 2017
  - 1.8.0, 18 Dec 2013
  - 1.7.0, 18 Dec 2010
  - 1.2.0, 5 Feb 2007
  - 1.1.0, 21 Aug 2006

**Maintenance status: development has ended.**
- 5 Mar 2024: "The lifetime of ARTA development has come to an end." Also: "After more than twenty years of ARTA software development I decided to stop development" (W3).
- 30 Mar 2024: "ARTA license key selling stopped" (W1).
- April 2024: "The firm ARTALABS is closed" (W1).
- December 2024: freeware. Support continues only for licence holders: "The user support continues for all licensed users." (W1).
- The site was promised "active in 2025" (W1). It still served pages on 2026-12-07, and the HTML pages show Last-Modified 7 Mar 2025.

**First release.**
- The first pre-release was on 15 Jun 2005: "June 15, 2005; First pre-release version of the ARTA" (A8). Its manual is version 0.9.7, PDF created 2005-06-16 (M0 p. 1 [idx 0]).
- The first release version came out on 24 Apr 2006: "April, 24, 2006. First release version of ARTA ready for download" (A10).
- The copyright line reads 2004–2024 for ARTA and STEPS (M1 p. 1, M2 p. 1) and 2005–2024 for LIMP (M3 p. 1).
- A secondary source (S1) says the software has been "on the market since February 2006". This disagrees with the developer's own April 2006 date.

**Platforms.**
- Natively, ARTA runs on Windows only.
  - The manual lists "Operating systems: Windows Vista / 7 / 8 / 10 / 11" (M1 §1.1 p. 6 [idx 5]).
  - The download page says "Windows 7 / 8 / 10 / 11 (Windows XP was supported up to version 1.9.5)" (W2).
  - In 2005 it was "Windows 98/Me/2000/XP" (M0 p. 4 [idx 3]).
- ARTA is a 32-bit program. The developer hopes it will run "on Windows for many years (while Windows support 32-bit programs)" (W3, 5 Mar 2024). It installs to "ProgramFiles(86)\ArtSoftware" (W2).
- Linux and macOS are supported only through Wine, according to the developer: "by using Windows emulator programs: Wine on Linux, and Crossover (version of Wine) on Mac." (W2). See section C for the Wine notes.

**Distribution.**
- One installer, ArtaSetup198.exe (11.9 MB), contains "ARTA.EXE, LIMP.EXE, STEPS.EXE, and html-help files ARTA.CHM, LIMP.CHM, STEPS.CHM" (W2).
- The PDF manuals are separate downloads (W2).
- As an alternative, one can "just copy the files "ARTA.exe" and "ARTA.chm" to some folder" (M1 p. 6 [idx 5]).

---

## B. Licence and price

**Current statements.**
- "ARTA software license key for versions 1.x.x is not selling anymore. Now ARTA software is a freeware." (W2)
- "ARTA software has become freeware in December, 2024. The Copywrite owner is author Ivo Mateljan." (W1; the spelling is the developer's.)
- "No part of software or user manual pages may be copied, reproduced or anyway re-used separately without the written permission of the author." (W2)
- The manual says "Copyright © Ivo Mateljan, 2004 - 2024. All rights reserved." (M1 p. 1 [idx 0]).
- So the software is closed-source freeware. No source release, open licence or redistribution permission is stated.
- The 1.9.8 manual still lists the menu item "Registration - shows license registration / user information" (M1 Appendix p. 193 [idx 192]).

**History, all from the developer's own pages, live or archived.**

| Period | Terms | Source |
|---|---|---|
| Jun 2005 – Apr 2006 (pre-release) | "This pre-release version of ARTA software is free for personal use." | A9 (archived 2006-03-04) |
| Apr 2006 announcement | "The price will be 79 euros for the personal licence, and 149 euros for the comercial multi-user licence." | A10 |
| 26 Apr 2006 | "Started licence key ordering using Share*It" | A10 |
| 2012 | "ARTA Software is classified as "shareware". To use it you have to pay for the user license key." Personal licence: "The price for the personal license is 79 euros." Commercial: "The price for the commercial license is 149 euros." Keys were also sold by postal order through "the ARTA Croatian distributor - Media Audio d.o.o". | A1 (2012-03-30) |
| 2019 | Same prices. Universities: "In large firms and universities one license covers one of its institution/department." Key scope: "License key is vallid for all versions 1.x.x." | A2 (2019-04-22) |
| 2023 – Feb 2024 | Same prices, paid via "ShareIt (My Commerce)". Keys: "The license key is the same for ARTA, LIMP and STEPS programs, and must be entered for each of them." | A3, A4 |
| 30 Mar 2024 | Key sales stopped. The page then said "ARTA software license key for versions 1.x.x is not selling anymore." | W1, A5, A6 |
| Dec 2024 → now | Freeware | W1, W2, A7 |

- The privacy page confirms the payment channel: "when they place an order for our products using Shareit payment service" (W6).
- At the March 2024 close the developer wrote: "It is fullfilled the promise that ARTA users will get all versions 1.x.x. freely." (W3).
- There were only two licence types, personal and commercial (institutional or multi-user). I found no separate educational or professional tier; universities were covered by the commercial licence per institution or department (A2).
- No price change between 2006 and 2024 appears in any capture I read.
- A secondary source (S1, Voice Coil/audioXpress, 2018) quotes "$98" single-user and "$185" multiple-user. These are presumably dollar equivalents and do not come from the developer.

**What the unregistered (demo) mode could and could not do.**
- 2012: "The demo mode of programs is fully functional except loading and saving of files." (A1)
- 2023: the same, ending "except loading and saving of files are disabled." (A3)
- April 2024: "It is fully functional except you can't do file input/output operations." (A5)
- Since 1.2.0 (2007), the directivity tool was also restricted: "The Directivity pattern tool needs lot of file manipulations, so it can be used only in registered version." (W3)

---

## C. Software stack

**Development environment, stated by the developer.** News entry of 28 May 2014: "The version 1.8.1 was developed with Microsoft Visual Studio 2013. Before that ARTA was developed using Visual Studio 2008." (W3). The same entry adds that VS2013 "has put some restriction on OS usage, and compiler was set up for new generation of procesors". The result was that 1.8.1 worked only from Windows XP SP3 and failed on old AMD Athlons, which 1.8.2 fixed (W3).

**Architecture: 32-bit Windows desktop program.**
- It is 32-bit (W3, 5 Mar 2024; install path in W2).
- It stores settings in the Windows registry: "All registry data will be saved automatically at the first program execution." (M1 p. 6 [idx 5]).
- Help is in Microsoft HTML Help (.CHM) files (W2).
- It has been DPI-aware since 1.9.2 (M1 p. 6 [idx 5]; W3).

**Language and GUI framework: not stated anywhere I read.** Four indirect signs point to C/C++ with native Win32 controls, possibly MFC (inference):
1. Every binary file format is documented in C syntax, for example `char filesignature[4] … #if (version >= 0x0101)` (M1 §4.6.1 p. 76 [idx 75]). STEPS and LIMP do the same (M2 p. 26 [idx 25]; M3 p. 30 [idx 29]).
2. The manuals use MFC-style vocabulary: "property sheet", "dialog bar", "control bar" and "status bar" (for example M1 p. 81 [idx 80]: "It is a property sheet with four pages"; p. 94 [idx 93]: "Dialog bar").
3. A third-party AutoIt macro clicks a control by class instance "Button1" (AN8 p. 12 [idx 11]). That is the native Win32 Button class, not a .NET WinForms class (unverified background).
4. Visual Studio itself is stated (above).

There is no statement on runtime libraries or redistributables.

**Numerics.**
- The FFT runs in 64-bit or 32-bit floating point: "can process data in 64-bit and 32-bit floating point format" (AN3 p. 1 [idx 0]). It is toggled by "Use 64-bit FFT - activates/deactivates FFT double precision processing" (M1 p. 192 [idx 191]).
- The 1.1.1 entry: "FFT 64-bit processing is now standard." (W3).
- LIMP's nonlinear least-squares fitting lists "User Guide for MINPACK-1" in its references (M3 p. 47 [idx 46]; also P2012 p. 6 [idx 5]). This suggests a MINPACK-type Levenberg–Marquardt solver, but neither document says the code uses it (inference).

**Wine.** The developer's instructions (W2) are:
- "First install Windows emulator program Wine and prrogram Winetricks"
- Then set default sound devices, set "screen dpi to 120", and choose the emulated Windows version.
- "In that case use program Winetricks to install original windous common control."

A 2011 third-party note said its macro was "(Not yet) working with Ubuntu LTS 10.4/ Wine 1.2.2." (AN8 p. 7 [idx 6]). I found no tested Wine compatibility statement for 1.9.8.

---

## D. Audio I/O

### Windows APIs
- The current audio dialog offers two driver types: "WDM – windows multimedia driver or one of installed ASIO drivers" (M1 §1.4 p. 14 [idx 13]). STEPS and LIMP use the same dialog (M2 p. 13 [idx 12]; M3 p. 15 [idx 14]).
- The "WDM" path is the Windows multimedia (MME) wave API. The 2005 manual is explicit: "ARTA uses standard Windows sound drivers (WMME on 98 and WDM -Extensible format on XP)." It adds: "We recommend WMME mode and 16-bit operation. So, leave the check box 'Extensible' unchecked." (M0 §1.4 p. 10 [idx 9]). That "Extensible" checkbox was the WAVEFORMATEXTENSIBLE option (inference). No later document renames this path.
- On Vista and later this path runs through the shared-mode audio engine (inference). The manuals describe the engine converting formats: "Operating system changes native resolution to floating point format for high quality mixing and eventually for the sample rate conversion." (M1 §1.4.1 p. 15 [idx 14]). They tell users to set the Windows default ("shared mode") format: "strongly recommended to use resolution 'Float' and set the sampling rate to the native format" (M1 p. 16 [idx 15]; screenshot Fig. 1.18, p. 17 [idx 16]).
- ASIO support was added in 1.7.0: "ASIO soundcard interface is implemented in ARTA, STEPS and LIMP programs." (W3, 18 Dec 2010). The developer recommends it: "On Windows 7 / 8 and Vista it is recommended to use ASIO drivers." (W2). Also: "Many drivers do not work stable under Windows 7." (M2 p. 16 [idx 15]).
- DirectSound, WASAPI (shared or exclusive) and WDM kernel streaming appear nowhere: I searched all three manuals for these terms and read the device-setup chapters in full.
- On other operating systems there is only Wine or CrossOver (W2). Which host API Wine then uses is not documented.

### How settings are chosen
- Setup→Audio Devices holds the driver, the input and output devices or ASIO channel pair, "Wave format", the AD/DA transient time, line-in and line-out sensitivities, preamplifier and power-amplifier gains, and microphone sensitivity. Setups are saved and loaded as `.cal` files (M1 §1.4 pp. 14–15 [idx 13–14]).
- Bit depth (WDM): "Wave format – chooses16-bit, 24-bit, 32-bit or Float." For ASIO: "This control has no effect in the ASIO mode, where a bit resolution has to be setup in the ASIO control panel." (M1 p. 14 [idx 13]).
- From the FAQ (W4):
  - "The 32-bit mode is alternative way of transferring 24-bit recorded data to computer". The developer recommends 32-bit "as it uses less processing power".
  - Resampling has a hidden cost: if the hardware rate differs, "this conversion does not change the cut-off frequency of the antialiasing filter."
- Since 1.8.0: "ASIO driver recognized true 24 bit format of I/O transfer" (W3).
- Sample rate is chosen per measurement window or dialog, and the limits differ by module:

| Module | Rates | Source |
|---|---|---|
| ARTA spectrum analyser | "8000, 11025, 16000, 22050, 32000, 44100, 48000, 88200 or 96000 Hz" | M1 p. 28 [idx 27] |
| ARTA impulse-response dialog | up to 192000 Hz shown (Fig. 5.3); "192kHz sampling rate enabled" since 1.2.0 | M1 p. 84 [idx 83]; W3 |
| STEPS | "from 11025 to 192000 Hz" | M2 p. 22 [idx 21] |
| LIMP | "from 8000 to 96000 Hz" | M3 p. 22 [idx 21] |
| SPL meter | 44100, 48000 or 96000 Hz | M1 p. 170 [idx 169] |
| Calibration | "44100 or 48000 Hz" | M1 p. 20 [idx 19] |

- **Channel count.** "ARTA always works with two input channels, and two output channels, treating them as stereo left and right channels." With ASIO the user picks "which pair of channels will be used in ARTA (1/2, 3/4, ..)" (M1 §1.4.2 p. 18 [idx 17]). STEPS says the same (M2 p. 17 [idx 16]), as does LIMP (M3 p. 18 [idx 17]). In ASIO mode, input and output must be on the same card ("mandatory in ASIO driver mode", M1 p. 14 [idx 13]).
- **Buffer sizes.** The limits are "IR measurement is 512k samples" (M1 p. 147 [idx 146]) and a storage-scope record "from 4k to 512k samples" (M1 p. 88 [idx 87]). The 1.9.7 news says buffers were enlarged so that reverberation times "larger than 12 seconds" can be measured (W3).

### Single-, dual- and semi-dual-channel modes, and how the card's own response cancels
- Four hardware setups are defined: dual channel, single channel, semi-dual channel, and loopback for testing the card (M1 §1.2 p. 8 [idx 7]).
  - In dual-channel mode the left input records the device output and the right input records the device input, through a voltage probe (Figs. 1.4–1.5, p. 9 [idx 8]).
  - In semi-dual mode, "the right line-input is used to measures the right line-output voltage" (p. 8 [idx 7]). This gives a timing reference without probing the device's input.
- **Dual-channel mode, H₁ estimator.** The response is $H_1(f)=\langle S_{xy}(f)\rangle/\langle S_{xx}(f)\rangle$: "This equation is usually called H1 estimator." (M1 §3.1 p. 59 [idx 58]). In the block diagram, both the reference and the response pass through the same A/D filter $A$ after the D/A filter $D$ (Fig. 3.2, p. 59). So $D$ and the common $A$ cancel in the ratio (inference from the figure). The FAQ calls this "ratio mode": it "is independent of excitation level as it gives the ratio of measured system output and measured system input voltage." (W4).
  - Coherence $\gamma^2$ is displayed (M1 §3.2 p. 60 [idx 59]).
  - Any remaining gain mismatch between the two channels is entered as "L/R channel diff. (dB)" (M1 p. 15 [idx 14]).
- **Single-channel mode.** The generated signal $g$ is assumed to be the excitation, so the estimate is biased: $H_e=H\,A\,D$ plus noise. "the estimated frequency response is always biased with transfer functions of A/D and D/A converters." (M1 §3.4 p. 63 [idx 62]).
  - Only magnitude is shown (M1 §4.1 p. 64 [idx 63]).
  - Only periodic noise is allowed in the real-time single-channel FR window (p. 64).
  - The developer's reason for the weaker mode: "due to limitation of the Windows sound driver, which does not keep the synchronicity between the signal playback and recording", so only time-domain synchronous averaging is possible and "The phase response can't be estimated with an absolute accuracy." (M1 p. 63 [idx 62]).
  - The FAQ adds: "Single channel mode always gives biased IR estimation", but with a poor card it "can give better S/N at low frequencies" (W4).
- **STEPS uses the same split.** Its dual channel is "frequency response mode or ratio mode"; its single channel is "a level mode" (M2 §1.3 p. 6 [idx 5]).

### Latency, delay and timing
- **Absolute time zero.**
  - Single channel: "In the single channel mode, zero time is undefined as PC-soundcard latency is not constant." The impulse-response maximum is placed near sample 300, so it "can't be used for absolute delay ("time of flight") estimation." (W4).
  - Dual channel: the zero is found automatically: "The "zero time" is determined automatically if measurement was made in the two-channel mode" (M1 p. 92 [idx 91]).
  - The default reference sits at sample 300 so that FIR pre-ringing stays visible: "ARTA shifts "zero time" to sample position 300." (W4).
- **Delay estimation.** The system delay is estimated "(to accuracy of one sample), from the position of maximum of the generalized cross-correlation function" (M1 §4.5 p. 75 [idx 74]; generalized cross-correlation since 1.9.3, W3). In the FR2 window, "it is possible to delay the acquisition of the input channel" (M1 p. 61 [idx 60]). The MLS "Use second channel as reference" option gives semi-dual operation, in which "an input/output delay is estimated to one sample accuracy" (M1 p. 86 [idx 85]).
- **Periodic excitation.** The FFT block length equals the period, and a pre-averaging period is played first, so I/O delay causes no bias (M1 §3.3 p. 61 [idx 60]). For swept sine, ARTA "starts to acquire the block of 2N samples" (M1 §5.2 p. 83 [idx 82]).
- **Startup and rate-change transients.** "AD/DA transient time on startup and on sampling rate change" can be set from 0 to 2500 ms (since 1.9.7, W3). The manual recommends "1500ms in ASIO mode or 900 ms in WDM mode", with ≤300 ms acceptable for RME-class units (M1 p. 15 [idx 14]). §6.1.9 (pp. 107–109 [idx 106–108]) is a procedure that measures this from loopback distortion.
- **ASIO buffers.** "ARTA automatically sets the buffer size for signal duration of 10 ms", and "In ARTA, the latency is not problem, as it is encountered in software" (M1 p. 18 [idx 17]). Also: "ARTA closes and releases ASIO driver when measurement stops" (same page).
- **Loopback and clocking.** The card must be a "Full duplex soundcard with synchronous clock for AD and DA converters" (M1 p. 6 [idx 5]; W2). In a 2003 paper the developer explains why. He disagrees with Farina's view that tight clock synchronisation is unnecessary: "difference in I/O sampling frequencies in a single channel system generates time compressed sweep image at the beginning of the impulse response." He adds: "In a dual channel system there is no this type of distortion" (P2003 PDF p. 9 [idx 8]; no printed page number).
- **Hardware trigger.** "'Trigger on right channel' enables generation of pulsed trigger signal on output right channel." (M1 §5.5.2 p. 90 [idx 89]).

### Voltage and microphone calibration
- Definition: "Calibration is a process which defines mapping of internal digital values D[i] to external analog voltage values V[i]." Sensitivity is the full-scale peak voltage: "Sensitivity = Vpeak_max (Volts)." (M1 §1.5 p. 19 [idx 18]).
- Output calibration: a 400 Hz sine at −3 dB is read on an external voltmeter, which gives the output sensitivity. That calibrated output is then looped back to calibrate both inputs (M1 §§1.5.1–1.5.2 p. 20 [idx 19]).
- The calibration holds only while the mixer is untouched: "Calibration is valid until we change the output volume control." (p. 20) and "…until we change the input volume control." (p. 21 [idx 20]).
- Microphone calibration: "For microphone calibration you must have a sound calibrator." The dialog defaults to 94 dB (M1 §1.5.3 p. 21 [idx 20]; Fig. 1.22 p. 19).
- Preamplifier and probe gains, and the power-amplifier gain (single-channel only), are entered in the setup dialog (M1 p. 15 [idx 14]).
- A protective probe circuit is given: "R1 = 8200 Ω and R2 = 910 Ω gives probe with -20.7 dB (0.0923) attenuation", with 4.1 V Zener clamps (M1 Fig. 1.6 p. 9 [idx 8]).

---

## E. Measurement features

### ARTA

**Impulse response (§5, M1 pp. 81–88 [idx 80–87]).** Four excitations are offered: "periodic noise, swept-sine, maximum length binary sequences (MLS) and external excitation." (p. 81).
- Periodic noise is a random-phase multisine: "A periodic noise is a signal that belongs to the class of random phase multisine signals (RPMS)." It is built by inverse DFT with crest factor below 10 dB (§2.7 p. 45 [idx 44]). It comes as white, pink (with adjustable low-frequency cutoff) or IEC 60268-16 speech spectra.
- Linear and logarithmic (Farina) sweeps are run non-periodically: "ARTA treats the swept-sine as a nonperiodic signal and uses it as an excitation signal in a Fourier analyzer with an H1 estimator." (p. 83 [idx 82]). The log sweep starts at 5 Hz since 1.9.6 (it was 10 Hz before), per the PIR header definitions (p. 77 [idx 76]).
- MLS response is computed by Hadamard transform (W4; M1 p. 86 [idx 85]).
- External-pulse excitation and triggered recording are also available (pp. 87–88).
- The developer's own verdict: "The MLS based system is inferior to swept-sine or periodic noise driven systems when implemented with a regular PC soundcard." (p. 88 [idx 87]).
- Averaging is either time-domain synchronous (repeat one sequence) or frequency-domain asynchronous (a new random-phase sequence per block). The second also suppresses nonlinear distortion (§3.3 pp. 61–62 [idx 60–61]).
- The maximum IR length is 512k samples (p. 147 [idx 146]).

**Real-time FFT analysers.**
- FR2 is the dual-channel window: continuous or periodic white or pink noise, or "any wideband external signal (i.e. music)", plus phase and coherence.
- FR1 is the single-channel window, with periodic noise only (§4.1 p. 64 [idx 63]).
- Averaging is none, linear or exponential, with optional pre-averaging and frequency-domain averaging (pp. 65–66 [idx 64–65]).
- Smoothing: "1/n-octave, where n can be: 1,2,3,6,9,12 and 24" using class-I IEC filters, "six pole bandpass Butterworth" (p. 66 [idx 65]).
- The noise floor is measured by switching off the generator and averaging. The manual notes that this noise floor "gives us the maximal dynamic range that can be obtained with a soundcard" (§4.2 p. 68 [idx 67]).

**Spectrum analyser and distortion (§2, pp. 26–57 [idx 25–56]).** It is "implemented as a real-time FFT based spectrum analyzer" (p. 26).
- Generators: sine (with 16/18/20-bit dither), two-sine, square, triangle, multitone, white and pink noise, periodic white/pink/speech noise, and a jitter test signal (pp. 26–27).
- FFT size from 4096 to 131072, with Uniform, Hanning, Blackman3/4, Kaiser5/7 and Flat Top windows (p. 28 [idx 27]).
- Averaging is linear, exponential or peak-hold. Overlapped averaging is "not implemented in ARTA SPA window" (p. 33 [idx 32]).
- Units are dBFS, dBV/dBu/SPL or PSD, with A/B/C weighting (p. 29 [idx 28]).
- THD and THD+N are given under both definitions (relative to the fundamental, or to the total). A low cut-off is user-set, and there is no high-frequency limit beyond the ADC anti-alias filter: "ARTA does not use a high frequency limiting." (p. 32 [idx 31]).
- IMD is computed by the power method, SMPTE/DIN 45043, the IEC 60268 MD2/MD3 and DFD2/DFD3 factors, and CCIF/ITU-T. The method is picked automatically from $f_2/f_1$: below 2 it is CCIF; above 7 it is DIN; in between it is the power method (pp. 48–50 [idx 47–49]).
- Multitone TD+N, DIM with square+sine, and ITU-T O.81, speech-range and user-filtered multitones (to CTA-1034A and IEC 60268-16 shapes, W3 1.9.4) are included (p. 50; pp. 51–53).
- The developer's rule of thumb: "If you get THD+N lower than 0.1% you have a usable soundcard." (p. 30 [idx 29]).
- AN3 claims THD+N "down to the order of 0.0003162% (-110 dB)" as a system figure (AN3 p. 1 [idx 0]).

**Harmonic distortion versus frequency, Farina method (§6.1.8, pp. 104–107 [idx 103–106]).** This uses the log-sweep distortion images. "all parts of PIR responses are gated with a time interval equal to distance from the 4th to the 3rd harmonic distortion response." (p. 107 [idx 106]). H2–H4 are shown in dB or % (p. 105).

**Impulse-response analysis (§6).**
- Gated FR is set by a cursor and marker; dual gating uses Gate1 against reflections and Gate2 of 100–200 ms for low-frequency tonal balance (pp. 93–96).
- Minimum phase, excess phase, group delay and phase-intercept distortion are available (§6.1.3).
- Low-frequency box diffraction scaling is a "2π/4π equalizer" (p. 103 [idx 102]).
- Step response, ETC, cumulative spectral decay and STFT sonograms are provided.
- Burst decay uses a period-based time axis computed by Morlet wavelet: "A complex Morlet wavelet analytic signal is used in convolution with system impulse response." (p. 119 [idx 118]).
- There are also downsampling and acoustic scale-model transformation with ISO 9613-1 air absorption (p. 92 [idx 91]).

**Room acoustics (§7).** ISO 3382 parameters are produced in 1/1 or 1/3-octave bands: T30, T20, T10, EDT, C80, C50, D50, Ts and BR (table, p. 129 [idx 128]).
- The decay curve is by "Schroeder backward integration" (p. 129).
- Three noise treatments are offered: truncation, truncation plus compensation, and subtraction (p. 132 [idx 131]).
- Spatial parameters IACC, LF and LFC are computed (§7.3).

**Speech intelligibility (§8).** MTF, STI, STIPA, STITEL, RASTI and %ALcons are computed by the indirect method: "ARTA uses the indirect method." (p. 142 [idx 141]). The implementation follows IEC 60268-16:2020 (W3 1.9.4) and includes artificial-mouth equalisation (p. 144 [idx 143]).

**Directivity (§9.1).** Waterfall, contour, polar and sonogram plots are produced, with Q, DI and beam-width. "The calculation follows recommendations from standard IEC 60268-21" (p. 153 [idx 152]).
- Spatial impulse-response groups are recorded automatically with a turntable (§9.15 pp. 162–164).
- Two turntable drivers exist: an external DIY .exe and a built-in driver for the Outline ET250-3D over Ethernet (§1.6 pp. 22–23).

**Meters (§9.2–9.6).** An integrating SPL meter logs up to 240 h. Its filters satisfy "IEC class 1 specifications on 48000 Hz, and IEC class 0 specifications on 96000 Hz" (p. 170 [idx 169]). Class-I results depend on a quiet computer, a linear card and an IEC 61672-1-class microphone and calibrator (p. 172 [idx 171]).
- Octave SPL is reported with NR, NC, PNC, RC and NCB ratings.
- Third-octave SPL is reported with Zwicker loudness in sone and phon.
- A two-channel voltmeter with third-octave analyser is included.

**Microphone correction.** "The file name must have extensions .MIC, .TXT or .FRD" (p. 21 [idx 20]). Correction is "Corrected level (dB) = Measured level (dB) – Compensation level (dB)" (p. 22 [idx 21]). It is magnitude-only and "not used in Impulse response time analysis" (W4).

**Communications testing.** ARTA supports point-to-point telephony and VoIP testing. An interrupted periodic noise "is applied to circumvent time-variant behavior of these systems" (M1 p. 11 [idx 10]; P2005). A plain old telephone line (POTS) interface circuit is given in Fig. 1.11.

### STEPS (M2)
- STEPS is a heterodyned stepped-sine analyser. It multiplies the response by $e^{-jk\omega t}$ and integrates over time $T$, giving bandwidth $1/T$, with a Kaiser window: "STEPS uses the Kaiser window." (§1.3 p. 5 [idx 4]).
- Its claimed advantage: "a larger dynamic range (at least 30dB), but measurements are much slower" (p. 3 [idx 2]).
- Steps are 1/6, 1/12, 1/24 or 1/48 octave. The transient time and the pause between bursts are each set to more than one-fifth of the reverberation time, which keeps the error below 1 dB (p. 7 [idx 6]).
- Harmonics D2–D5 and D6+ (6th–12th) are measured, with $\mathrm{THD}=100\sqrt{\sum_{k=2}^{12}A_k^2}/A_1$ (p. 6 [idx 5]).
- Stepped-amplitude modes are offered: distortion versus amplitude, linearity, loudspeaker displacement plus distortion (Xmax at 10 % THD, MD2 or MD3 using a laser sensor, pp. 44–45 [idx 43–44]; AN7 is titled after IEC 62458), and distortion-limited maximum SPL (§3.4).
- A low-frequency diffraction-scaling tool is included.

### LIMP (M3)
- The impedance is computed from a series reference resistor: $Z=R/(U_1/U_2-1)$ (§2.1 p. 4 [idx 3]).
- There are two modes:
  - Stepped sine at 1/24 or 1/48 octave.
  - FFT mode with pink periodic noise or an IEC 60268-21 multitone.
- The manual's comparison: "measurement in stepped sine mode theoretically has 36 dB better S/N ratio." (p. 5 [idx 4]).
- Recommended reference resistors are 10–27 Ω with a power amplifier, 40–100 Ω from a headphone output, or above 600 Ω from line out (p. 7 [idx 6]). The default circuit uses 47 Ω from the headphone output (p. 9 [idx 8]).
- Calibration compensates the channel gain ratio and the card's input impedance via the measured factor $aZ_{in}/(R+Z_{in})$ (§4.7 pp. 27–28 [idx 26–27]). It rejects channel differences above 3 dB (p. 27). Users are advised to enter $R\parallel R_{in}$ when they need better than 1 % accuracy (p. 27).
- Cable impedance can be subtracted (W3 1.8.0; M3 p. 29).
- Thiele–Small parameters come from either the Thiele–Small method or nonlinear least-squares fitting. Three lossy voice-coil models are available: L2R, L3R and L2RK (pp. 33–34 [idx 32–33]). Three mass methods are available: added mass, closed box and fixed mass (p. 36 [idx 35]).
- Resistor, inductor and capacitor values can be read at the cursor (§6 p. 44 [idx 43]).

### Hardware documented by the developer
I found no hardware sold by the developer.
- AN1 documents a DIY "ARTA MeasuringBox" v2.0 for "soundcards that do not have a microphone preamplifier". It uses a 27 Ω/10 W reference resistor, 8k2/910 Ω dividers, 4.1 V Zeners and two switches (AN1 pp. 1–3 [idx 0–2]).
- AN1 gives the overload math $P_{max}=(V_{pk}/r)^2/(2Z_{nom})$ (p. 5 [idx 4]).
- Its PCB variant is by Ralf Grafe and Heinrich Weber, with layout at a third-party shop, m1n1.de (p. 11 [idx 10]). I did not check what that shop sells.

---

## F. Automation and data formats

**Automation.** There is no scripting, COM, DDE or command-line API in any manual; I searched all three.
- The documented route is keyboard simulation through AutoIt: "Using a macro commands that simulate keyboard action, measurements with ARTA can be automated to a large extent." (AN8 p. 1 [idx 0]). This is a third-party macro by Fabian Reimann (2011, "To be used with AutoIT 3.3.6.1 and ARTA 1.7.", p. 7 [idx 6]). It drives menus by hotkeys such as `Send("!f")` and `Send("!r")` (p. 12 [idx 11]).
- The only built-in batch facility is the turntable loop.
- The external turntable driver interface is a program that must "accept two types of command line arguments". One is `-r`, which resets the zero position. The other is an integer from −360 to 360, the angle to rotate to (M1 §1.6.1 p. 23 [idx 22]).
- Keyboard shortcuts exist, for example "Alt-R-R-R starts and closes measurement in PIR window" (W3, 1.6.1).

**Native files.** The main formats are binary, with a 4-character signature, a version field and a trailing user-info text:
- `.PIR`: impulse response or time record, with fields for sample rate, length, input device, sensitivity, measurement type (1-channel, 2-channel or external), averaging type and count, generator type and subtype, peak levels, and cursor and marker. M1 §4.6.1 pp. 76–77 [idx 75–76].
- `.HSW`: STEPS frequency response with D2–D6 and THD arrays. M2 p. 26 [idx 25].
- `.LIM`: LIMP impedance as frequency, magnitude and phase. M3 p. 30 [idx 29].
- `.DPF`: directivity. M1 §9.14 p. 162 [idx 161].

There are also `.spl` (SPL history), `.oc1` and `.oc3` (octave and third-octave levels) and `.cal` (device setup) files (M1 pp. 170, 173, 180; p. 15). The STEPS distortion-versus-amplitude window title shows "untitled.vsd", but that format is not documented in the pages I read.

**Export.** Impulse responses export as "Microsoft PCM 16-bit .wav", 32-bit IEEE float .wav, MLSSA ASCII, ASCII time/amplitude, and Excel CSV with a selectable decimal separator (M1 §4.6.2 p. 78 [idx 77]). Frequency responses export as ASCII, CSV and FRD. Impedance exports as .zma or .txt (M3 p. 30). Graphs save as .png, .bmp or .jpg (M1 p. 24 [idx 23]).

**Import.**
- WAV: "Mono, stereo and multichannel files will be accepted with resolutions 16, 24 and 32 bit PCM and 32 bit floating point format", up to 512k samples (M1 p. 79 [idx 78]).
- ASCII, including CLIO ASCII time files, WinMLS `.WMB`, MLSSA `.TIM`, and MLSSA ASCII (same page).
- FRD as target or overlay curves, and ZMA/LIM as impedance overlays (M1 p. 101 [idx 100]).

---

## G. Design choices worth copying or avoiding, from the developer's own documents

**Worth copying**
1. **A reference channel by default.** The dual-channel H₁ ratio cancels the D/A and common A/D response and the output level, gives coherence, absolute zero time, and immunity to clock offset between playback and recording (M1 §3; W4; P2003 p. 9). For timing only, a semi-dual loopback reference is enough (M1 p. 8; AN1 p. 9 [idx 8]).
2. **Periodic random-phase multisine excitation.** Make the FFT length equal the period, play a pre-averaging cycle, and use frequency-domain asynchronous averaging. The developer concluded: "The frequency domain asynchronous averaging is the most effective type of averaging." (P2003 PDF p. 10 [idx 9]). Interrupted periodic noise handles systems with automatic gain control or voice activation (P2005 p. 1).
3. **Treat the sweep as aperiodic.** Record $2N$ samples, use the H₁ cross-spectrum, and keep the non-causal part to capture distortion images (M1 §5.2, §6.1.8).
4. **An explicit calibration chain.** Full-scale input and output sensitivities in mV peak, the L/R difference, preamplifier and probe gains, and microphone mV/Pa are all saved as `.cal`. The documentation is honest that calibration "is valid until we change the … volume control" (M1 §1.5).
5. **Robustness knobs exposed to the user.** A configurable start-up transient time with a method to measure it (§6.1.9), the zero time at sample 300 so pre-ringing stays visible, generalized cross-correlation delay finding, and a hardware trigger pulse on the right output (§5.5.2).
6. **Documented, versioned binary formats with free-text metadata,** plus broad interchange formats: WAV float, CSV, FRD, ZMA, MLSSA, WinMLS.
7. **Double-precision FFT as an option** (AN3). Also a pluggable hardware interface for the turntable through a two-argument external executable (§1.6.1).
8. **LIMP calibration that models the card's input impedance $Z_{in}$** instead of assuming an ideal voltmeter (M3 §4.7).

**Worth avoiding**
1. **A fixed two-in/two-out design even under ASIO** (M1 §1.4.2). There is no multichannel capture.
2. **No automation API.** Automation relies on fragile keystroke macros (AN8).
3. **A closed 32-bit Windows-only binary** whose survival depends on Windows keeping 32-bit support (W3, 5 Mar 2024), and no source code at end of life.
4. **Sample-rate limits that differ by module:** 96 kHz in the spectrum analyser and LIMP, 192 kHz in the impulse-response dialog and STEPS.
5. **Dependence on the Windows shared-mode engine** for the non-ASIO path. Hidden resampling leaves the anti-alias filter at the hardware rate (W4), and users must hand-match the Windows default format (M1 §1.4.1).
6. **Magnitude-only microphone correction** (W4) and no overlapped averaging in the spectrum analyser (M1 p. 33).
7. **Single-channel mode** cannot give absolute delay or accurate phase (W4; M1 p. 63). The developer kept it only for poor cards.

---

## H. Unknowns

- The implementation language and GUI framework are never stated. C/C++ with Win32 or MFC is my inference; only Visual Studio 2008→2013 and 32-bit are stated.
- I could not confirm whether the 1.9.8 "WDM" path is still the WinMM wave API. Only the 2005 manual says "WMME". WASAPI exclusive mode, DirectSound and kernel streaming are never mentioned.
- The achievable rates under the WDM path versus ASIO, and the true maximum per device, are not specified beyond the dialog lists.
- How the 1.9.8 freeware build is unlocked is not stated: no key is published, and the installer was "refreshed for freeware install of program LIMP".
- I found no formal licence text (EULA) or redistribution permission for the freeware.
- Whether 1.9.8 has functional changes over 1.9.7 is unknown; no change list was published.
- Wine compatibility of current versions is not stated beyond the setup instructions.
- The content of the 1999 WASPAA paper is unread: the publisher's copy is closed access, and Semantic Scholar shows no abstract.
- No DOIs exist in Crossref for the Alps-Adria congress papers, the 1989 ICA papers or the 1993 journal paper. These are not DOI-registered in Crossref as far as my searches show.
- The STEPS `.vsd` format is undocumented in the pages I read.

---

## Papers by Mateljan that describe ARTA's methods (question 7)

| Paper | DOI | What it supports |
|---|---|---|
| I. Mateljan, "Signal selection for the room acoustics measurement," *Proc. 1999 IEEE WASPAA*, New Paltz, NY, pp. 199–202 | **10.1109/ASPAA.1999.810884** (Crossref; resolves to IEEE Xplore document 810884) | Cited as reference [1] in M1 (p. 188 [idx 187]) and M3 (p. 47 [idx 46]). I could not read it, so I cannot say which claims it supports. |
| I. Mateljan, K. Ugrinović, "The Comparison of Room Impulse Response Measuring Systems," 1st Alps-Adria Acoustics Association Congress, Portorož, 2003 (ISBN 961-6238-73-6 per W4) | none found (Crossref search 2026-12-07) | Compares white/pink noise, sweep, MLS and RPMS excitations. It supports ARTA's preference for pink periodic noise or log sweep ("a random phase multisine gave the best estimation, otherwise excellent results were obtained with a log-sweep excitation", PDF p. 1 [idx 0]), the I/O clock argument (p. 9 [idx 8]), frequency-domain asynchronous averaging, and the dual-channel card requirements (p. 10 [idx 9]). W4 points users here for MLS versus Fourier analysers. |
| I. Mateljan, "Audio Quality Measurements in Communication Systems," 2nd Alps-Adria Congress, Opatija, 2005 (ISBN 953-95097-0-X) | none found | Supports the interrupted periodic noise method: "we propose method for measuring frequency and impulse response with interrupted periodic noise" (p. 1 [idx 0]). Also supports speech multitone total distortion, and the conclusion that classical THD and IMD "are useless in coded systems" (p. 9 [idx 8]). |
| I. Mateljan, H. Weber, A. Dorić, "Detection of Audible Resonances," 3rd Alps-Adria Congress, Graz, 2007 | none found | Supports CSD versus Morlet-wavelet burst decay versus pole-zero identification; "The burst decay envelope is obtained by Morlet wavelet transform." (p. 10 [idx 9]). This matches M1 §6.5. |
| I. Mateljan, M. Sikora, "Estimation of Loudspeaker Driver Parameters," 5th Alps-Adria Congress, Petrčane (Zadar), 12–14 Sep 2012 | none found (bibliographic record CROSBI 594044, secondary) | Supports LIMP's L2R, L3R and L2RK models and its linear and nonlinear least-squares fitting: "Methods presented in this paper are implemented in the program LIMP" (ELA-02 p. 6 [idx 5]). M3 p. 34 refers readers to it. |
| I. Mateljan, "Loudspeaker Minimum Phase Estimation," 13th ICA, Belgrade, 1989 | none found | Compares Hilbert, cepstrum and system-identification methods for minimum phase (p. 1 [idx 0]). This is background for ARTA's minimum and excess phase. |
| I. Mateljan, "Models for the Estimation of the Loudspeaker In-Room Response," *Int. J. Engineering Modelling* 6(1–4), 1993, ISSN 1330-1365 | none found | Image-source in-room modelling (p. 1 [idx 0]). This is background only. |

Further references that appear inside these papers, which I did not look up: Mateljan and Ugrinović, "The Fourier Analyzer for Acoustical Measurement," *Proc. ELMAR 2001* (no DOI found); Mateljan, "Impulse Measurement System Identification," 13th ICA 1989, vol. 4, pp. 85–89 (cited in P2007).

---

## I. Sources

All local files are under `sources/arta/`. Each entry gives the URL, what it is, the version it describes and the local file; everything was read on 2026-12-07.

**Developer website (current)**
- W1: https://www.artalabs.hr/index.htm. Home page and freeware notice, describing 1.9.8. Local: `sources/arta/html/index.htm`
- W2: https://www.artalabs.hr/download.htm. Install page with freeware statement, requirements and Wine notes; 1.9.8. Local: `sources/arta/html/download.htm`
- W3: https://www.artalabs.hr/news.htm. Version history 2006–2024. Local: `sources/arta/html/news.htm`
- W4: https://www.artalabs.hr/faqs.htm. FAQ. Local: `sources/arta/html/faqs.htm`
- W5: https://www.artalabs.hr/support.htm. Application notes and papers list. Local: `sources/arta/html/support.htm`
- W6: https://www.artalabs.hr/privacy.htm. Privacy policy mentioning Shareit ordering. Local: `sources/arta/html/privacy.htm`
- Also saved but not cited: links.htm at `sources/arta/html/links.htm`

**Manuals (version 1.9.8, December 2024)**
- M1: ARTA User Manual, https://www.artalabs.hr/download/ARTA-user-manual.pdf (207 pp). Local: `sources/arta/ARTA-user-manual.pdf`
  - Pages read: 1–33, 45, 48–50, 58–68, 75–84, 86, 88, 90, 92–94, 103, 105–109, 119, 125, 129, 132, 142, 144, 147, 153, 162–163, 170, 172, 188–190, 192–193.
- M2: STEPS User Manual, https://www.artalabs.hr/download/STEPS-user-manual.pdf (52 pp). Local: `sources/arta/STEPS-user-manual.pdf`
  - Pages read: 1–8, 13–17, 22, 26, 38, 45, 49.
- M3: LIMP User Manual, https://www.artalabs.hr/download/LIMP-user-manual.pdf (47 pp). Local: `sources/arta/LIMP-user-manual.pdf`
  - Pages read: 1–5, 7, 9, 15–16, 18, 22, 27–28, 30, 33–34, 36, 42, 44, 47.
- M0: ARTA User Manual v0.9.7 (pre-release, PDF dated 2005-06-16), archived copy http://web.archive.org/web/20060319104148/http://www.fesb.hr:80/%7Emateljan/arta/download/ARTA-user-manual.pdf. Local: `sources/arta/wayback/ARTA-user-manual_20060319.pdf`
  - Pages read: 1, 4, 10.

**Application notes**
- AN1: ARTA MeasuringBox v2.0, rev. 3 (PDF dated 2021-02-09), https://www.artalabs.hr/AppNotes/AN1-MeasuringBox-Ver2-Rev3Eng.pdf. Local: `sources/arta/appnotes/AN1-MeasuringBox-Ver2-Rev3Eng.pdf`. Pages read: 1–5, 9, 11.
- AN3: "Why 64-bit Processing", rev. 03, https://www.artalabs.hr/AppNotes/AN3-Why-64bit-Rev03eng.pdf. Local: `sources/arta/appnotes/AN3-Why-64bit-Rev03eng.pdf`. Pages read: 1, 5.
- AN8: AutoIt repetitive measurements, third-party author F. Reimann, 2011, for ARTA 1.7, https://www.artalabs.hr/AppNotes/AN8-Repetitive%20measurements%20with%20script%20language%20AutoIT%20EngRev1.pdf. Local: `sources/arta/appnotes/AN8-Repetitive_measurements_with_script_language_AutoIT_EngRev1.pdf`. Pages read: 1–3, 6–7, 10, 12–13.

**Archived developer pages (Wayback Machine)**
- A1: http://web.archive.org/web/20120330021713/http://www.artalabs.hr:80/download.htm. Local: `sources/arta/wayback/download_20120330021713.htm`
- A2: http://web.archive.org/web/20190422160306/http://www.artalabs.hr:80/download.htm. Local: `sources/arta/wayback/download_20190422160306.htm`
- A3: http://web.archive.org/web/20230630204519/https://www.artalabs.hr/download.htm. Local: `sources/arta/wayback/download_20230630204519.htm`
- A4: http://web.archive.org/web/20240225225031/https://www.artalabs.hr/download.htm. Local: `sources/arta/wayback/download_20240225225031.htm`
- A5: http://web.archive.org/web/20240408224537/https://www.artalabs.hr/download.htm. Local: `sources/arta/wayback/download_20240408224537.htm`
- A6: http://web.archive.org/web/20240921181356/https://artalabs.hr/download.htm. Local: `sources/arta/wayback/download_20240921181356.htm`
- A7: http://web.archive.org/web/20241211011118/https://artalabs.hr/download.htm. Local: `sources/arta/wayback/download_20241211011118.htm`
- A8: http://web.archive.org/web/20051211035551/http://www.fesb.hr:80/~mateljan/arta/. Local: `sources/arta/wayback/fesb_index_20051211035551.htm`
- A9: http://web.archive.org/web/20060304233525/http://www.fesb.hr:80/%7Emateljan/arta/download.htm. Local: `sources/arta/wayback/fesb_download_20060304233525.htm`
- A10: http://web.archive.org/web/20060707032701/http://www.fesb.hr:80/~mateljan/arta/news.htm. Local: `sources/arta/wayback/fesb_news_20060707032701.htm`
- Also saved but not cited: `sources/arta/wayback/download_20150520084303.htm`

**Papers (copies hosted on https://www.artalabs.hr/papers/)**
- P2003: im-aaaa2003.pdf. Local: `sources/arta/papers/im-aaaa2003.pdf`. Pages read: 1, 9, 10.
- P2005: im-aaaa2005.pdf. Local: `sources/arta/papers/im-aaaa2005.pdf`. Pages read: 1, 9.
- P2007: im-aaaa2007.pdf. Local: `sources/arta/papers/im-aaaa2007.pdf`. Pages read: 1, 10.
- P2012: Mateljan-ELA-02.pdf. Local: `sources/arta/papers/Mateljan-ELA-02.pdf`. Pages read: 1, 6.
- P1989: minphase-ica89.pdf. Local: `sources/arta/papers/minphase-ica89.pdf`. Page read: 1.
- P1993: Mateljan-InRoomResponse.pdf. Local: `sources/arta/papers/Mateljan-InRoomResponse.pdf`. Page read: 1.
- P1999: DOI 10.1109/ASPAA.1999.810884, verified through the Crossref API (pages 199–202). Local record: `sources/arta/crossref_waspaa.json`. Other Crossref search results are in `sources/arta/` (`crossref_mateljan.json`, `crossref_q1.json` to `crossref_q8.json`).

**Secondary sources**
- S1: V. Dickason, "VC Spotlight: ARTA Audio Measurement and Analysis Software," audioXpress, 25 Jul 2018 (from Voice Coil, May 2018), describes 1.9.1. https://www.audioxpress.com/article/vc-spotlight-arta-audio-measurement-and-analysis-software
- S2: CROSBI bibliographic record for the 2012 paper, https://www.bib.irb.hr/594044 (seen in search results only, not opened).

**Downloaded but not used for any claim (keyword-searched only)**
- The third-party ARTA Handbook 2.4 English and the STEPS and LIMP tutorials 2.4 (H. Weber / C. Dunn).
- AN2, AN4, AN5, AN6, AN7 and AP-9.
- Horvat_aaaa2007.pdf and Jambrosic-aaaa2007.pdf.

All are in `sources/arta/appnotes/` and `sources/arta/papers/`.

**Not downloaded.** No executables, installers or archives were downloaded. Only an HTTP HEAD request was made on ArtaSetup198.exe to read its date.

**Rendered page images.** These are in subfolders of `renders-not-kept/arta/`.

**Helper scripts.** All are in `scripts_archive/research_helpers/arta/` and are run with `python -I`; they add the user site-packages path explicitly so PyMuPDF loads.
- `scripts_archive/research_helpers/arta/html2text.py` converts saved HTML to text and lists links.
- `scripts_archive/research_helpers/arta/pdfinfo.py` prints page count, metadata, outline and per-page text heads, and greps text only to locate pages.
- `scripts_archive/research_helpers/arta/render.py` renders selected PDF pages to PNG at 160 dpi.
- `scripts_archive/research_helpers/arta/crossref_list.py` lists Crossref search results.