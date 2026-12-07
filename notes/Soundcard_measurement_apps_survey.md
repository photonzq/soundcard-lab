# Sound-card measurement programs: licences, features and audio stacks

This note surveys programs that turn a PC sound card into a measuring instrument, as groundwork for writing a new
one. It covers Visual Analyser (VA), ARTA with its companion programs STEPS and LIMP, Daqarta and Room EQ Wizard
(REW), and, for pulse-height analysis of scintillation detectors, Theremino MCA. For each program it gives the licence
and price, the main measurements and how they are made, the software stack (language, framework, runtime) and the
audio stack: which Windows audio interfaces the program uses, and how it keeps its input and output aligned in time.
Section 1 explains the Windows interfaces first, because the differences between the programs only make sense against
them. Sections 7 and 8 add the other sound-card pulse-height analysers and ROGA Instruments' freeware page, Section 9
the other analysers worth reading (most of them open source), Section 10 the audio libraries and their licences, and
Section 11 the estimates that bear on a home-built analyser and multichannel analyser (MCA). Section 12 asks how well a
software MCA performs on a high-end 24-bit, 192 kHz USB audio interface, for gamma spectroscopy and X-ray fluorescence,
including the gain stability that interface makers do not document. Section 13 compares software stacks for the new
program and suggests one, and Section 14 lists what remains open.

Versions, prices and licence terms are as read on 7 December 2026. Each program's evidence, with page, section and
line locators, is kept in `research_records/` (one file per program), the downloaded pages and manuals in
`sources/`, and every script behind the figures and numbers in `scripts_archive/` (index in its README). The note sits
in the `notes/` folder of the project, next to the engine prototype in `../engine/`.

## 1. How a Windows program reaches the sound card

The interface a program uses decides three things that set the accuracy of every measurement in this note: whether
the samples it receives are the converter's own codes or a mixed, resampled and processed copy of them, whether the
program learns that samples were lost, and whether its input and output start together. Figure 1 shows the six
interfaces and the paths they take to the hardware, and Table 1 compares them.

![Figure 1](figures/windows_audio_paths.png)

*Figure 1. The six ways a Windows program reaches a sound card. MME, DirectSound and WASAPI in shared mode end in the
Windows audio engine, which mixes, converts and processes the samples; WASAPI in exclusive mode and kernel streaming
reach the Windows driver directly; ASIO bypasses the Windows audio stack and talks to the card maker's own driver. The
dotted path is a universal ASIO driver (ASIO4ALL, FlexASIO), which hands the data to the ordinary Windows driver.
Samples travel down for playback and up for capture. Drawing: `scripts_archive/fig_windows_audio_paths.py`.*

**The shared path.** The Windows audio engine (Audiodg) mixes all shared-mode streams in software [M4]. It converts
the program's samples to floating point, requires a shared-mode stream to have the channel count and sample rate of
the device's shared-mode format unless the program asks for automatic conversion, and converts back to the device
format [M2]. Audio processing objects (APOs, the "enhancements" of the Windows sound panel) sit in this path, and
session and stream volume act only on shared-mode streams [M1; M6]. MME (the waveIn and waveOut functions of WinMM)
and DirectSound end in the same engine: Microsoft names the core audio APIs as the foundation of DirectSound and the
waveXxx functions, and places waveOut and DirectSound streams in shared-mode audio sessions [M3]; FlexASIO's
documentation states directly that both are thin layers over shared-mode WASAPI [L9]. Microsoft calls
Waveform Audio a legacy feature and recommends WASAPI for new programs [M11]. Shared-mode WASAPI has a raw mode
(`AUDCLNT_STREAMOPTIONS_RAW`), which removes stream and mode effects but keeps any endpoint processing that is always
on [M5]; raw capture may still contain linear equalisation that flattens the frequency response [M6].

**The direct paths.** In WASAPI exclusive mode the data go straight between the program's buffer and the buffer the
driver reads, without mixing, rate conversion or software volume, and only formats the hardware supports are
accepted [M10; M2]. Microsoft's current advice is that a program with a hard requirement for bit-exact data or custom
sample rates should use exclusive mode [M1]. A hardware volume control and any processing in the codec or a DSP still
act [M1]. The user can forbid exclusive access to a device in the Windows sound settings, in which case opening the
stream fails with a specific error and the program has to fall back to shared mode [M1; M12]. Kernel streaming (WDM-KS) opens the driver's pin below the engine; Microsoft documents it as a driver-level
interface, not an application interface [M13], and a device opened this way is usually not available to the engine at
the same time. ASIO is not part of Windows: the program loads the card maker's ASIO driver, and whether the samples
arrive unchanged depends on that driver, which may even dither the lowest 8 bits of 24-bit data packed in 32-bit
words [S5, §III.7, p. 34].

**Gaps and time stamps.** For a pulse-height analyser this column of Table 1 matters most, because a count rate is a
number of counts divided by the time the analyser actually saw. WASAPI's `IAudioCaptureClient::GetBuffer` returns
each packet with the device position of its first frame and the performance-counter (QPC) time at which that frame was
recorded, together with a `DATA_DISCONTINUITY` flag, usable for glitch detection from Windows 7 on, and a
`TIMESTAMP_ERROR` flag [M7; M8]. `IAudioClock::GetPosition` gives a device position that never decreases and is
correlated with QPC [M9]. MME offers neither: `waveInGetPosition` is not supported since Windows Vista [M14], and a
returned buffer carries only a "done" flag. ASIO passes the sample position and system time of each buffer to the
program's `bufferSwitchTimeInfo` callback, and SDK 2.3 adds an optional overload report, `kAsioOverload`, for drivers
that can detect dropouts [S5, pp. 6–9 and 27–28].

**Input and output alignment.** ASIO starts input and output together and serves both in one callback, with the input
at least one buffer behind the output [S5, pp. 13 and 26]. Every other interface runs capture and playback as two
independent streams without a common start, and WASAPI offers no synchronisation of the two [M10]. This is why each
program in Sections 3 to 6 that measures a transfer function records the stimulus on a second input, as a loopback
reference, instead of trusting the timing of the output.

*Table 1. The six Windows audio interfaces compared, from Microsoft's documentation [M1–M14] and Steinberg's ASIO SDK
documentation [S5].*

| Interface | Passes the audio engine | Samples arrive unchanged | Gap and time information for the program | Input and output alignment |
|---|---|---|---|---|
| MME (waveIn, waveOut) | Yes | Not guaranteed: floating-point mix, rate conversion, effects, volume | None: no position function since Vista, only a done flag per buffer | Two separate streams |
| DirectSound | Yes | Not guaranteed | Byte cursors in a circular buffer, no overflow flag | Two separate streams |
| WASAPI shared | Yes | Not guaranteed, also in raw mode | Device position and QPC time per packet, discontinuity flag | Two separate streams |
| WASAPI exclusive | No | Yes up to the driver; hardware gain and codec processing still act | As shared mode, plus a buffer-error return | Two streams, alignable through their device positions |
| WDM kernel streaming | No | Yes up to the driver | Position registers; packet counters with Windows 10 drivers | Two separate pins |
| ASIO | No (maker's driver) | Up to the driver | Sample position and system time per buffer; optional overload report | One callback, common start |

On macOS, Core Audio works in 32-bit floating point, and its input unit does not resample: the device rate and the
program's rate must match [AP1]. On Linux, an ALSA `hw:` device is a raw path to the driver, while `plughw:` converts
channels, rate and format on request [AL1].

## 2. The five programs side by side

Table 2 gives the facts that decide which program to learn from, and Figure 2 sets the five against the interfaces of
Section 1 and the capabilities discussed in Sections 3 to 7.

*Table 2. The five programs, as read on 7 December 2026. The sources are given in Sections 3 to 7.*

| Program and version | Maker | Licence and price | Language and framework | Windows audio interfaces | Other systems | Automation |
|---|---|---|---|---|---|---|
| Visual Analyser 27.06 (installers dated 4 Dec 2026) | Alfredo Accattatis, SillanumSoft, Italy | Proprietary freeware for personal, educational, scientific and commercial use; closed source | C++, Embarcadero C++Builder, VCL; 32 and 64 bit | MME, WASAPI shared and exclusive, ASIO | Wine only | None |
| ARTA, STEPS and LIMP 1.9.8 (Dec 2024) | Ivo Mateljan, ARTALABS, Croatia | Freeware since Dec 2024 (before: €79 personal, €149 commercial); closed source; development ended March 2024 | Visual Studio 2008/2013 build; 32-bit Win32; language not stated | MME ("WDM" in the program), ASIO | Wine or CrossOver only | None (keystroke macros) |
| Daqarta 12.0.0 (15 Feb 2026) | Bob Masta, Interstellar Research, USA | Free since v12 (before: USD 29 personal, USD 99 professional); closed source | MASM32 assembly by the author's own account; 32-bit Win32 | MME only, 16 bit | None stated | Macro language, Windows-message remote control, command-line client |
| REW 5.31.3 (25 Jul 2024); beta 5.40 b155 (6 Dec 2026) | John Mulcahy, UK | Free, including commercial use; closed source; optional Pro upgrade USD 100 | Java with Swing and FlatLaf; bundled Java 8 (release) or 17 (beta) | Java Sound (DirectSound underneath), WASAPI exclusive, ASIO | macOS (Core Audio), Linux (ALSA) | REST API on localhost; automated sweeps need Pro |
| Theremino MCA 7.4 (8 Apr 2024) | Theremino team, Italy | Free, source published as a zip; the stated terms conflict (Section 7) | VB.NET, Visual Basic 2008, .NET 3.5, x86, Windows Forms | MME, 16-bit mono | Wine | Shared-memory output to other Theremino programs |

![Figure 2](figures/program_matrix.png)

*Figure 2. The five programs against the Windows audio interfaces of Figure 1 and eight capabilities. A half-filled
circle means partly, indirectly or only in a paid tier: Daqarta records a loopback on a second input as a timing aid
but forms no transfer function from it, REW's API needs the Pro upgrade for automated sweeps, and Theremino MCA only
writes its counts to shared memory. "Reference channel" means a transfer function or time zero taken from a loopback
of the stimulus on a second input. Drawing: `scripts_archive/fig_program_matrix.py`.*

Four points stand out. All five programs are free today: ARTA since December 2024 [A1], Daqarta since February 2026
[D2], VA and REW always, REW with an optional paid upgrade [R2], and Theremino MCA with its source. Only Theremino
publishes source code. Only VA and REW use a path that bypasses the Windows audio engine other than ASIO, namely
WASAPI exclusive mode; ARTA, Daqarta and Theremino MCA rely on MME, which ends in the shared engine. Only REW has a
documented automation interface, and only Theremino MCA measures pulse heights.

## 3. Visual Analyser

Visual Analyser is the broadest single program in the survey, and the only one whose internals its author has
described in a thesis and in conference and journal papers [V8–V11], which makes it the best-documented model of a
complete sound-card instrument suite.

**Maker, versions and licence.** VA is written by Alfredo Accattatis and published as SillanumSoft. The current
release is 27.06, the "Raffaele" edition; its installers carry the server date 4 December 2026, and the history page
lists about 30 releases in 2026 alone [V4]. The earliest public description is the author's article on version 3.4
in Elettronica In of December 2003/January 2004. The download page calls VA freeware, free for personal, educational,
scientific and commercial use; the unmodified package may be passed on free of charge, modified versions may not, and
the program is proprietary with all rights reserved [V1]. The EULA, titled "Version 2026 - Draft", adds that no source
code is provided, that reverse engineering is prohibited except where mandatory law permits it, and that VA does not
by itself give certified or traceable measurements [V2, §§2–6]. An older one-page licence still linked from the
legacy site forbids redistribution altogether and contradicts the current terms [V13].

**Software stack.** VA is C++ built with Borland's, now Embarcadero's, C++Builder and its VCL user interface [V5;
V8, p. 3]: C++Builder 6 in 2006, C++Builder 2007 in 2008 and C++Builder 2010 in 2010, with 64-bit builds since 2014
[V11, pp. 15–19; V10, p. 91; V12]. The acquisition thread runs at Windows real-time priority, and the arithmetic uses
80-bit extended floating point [V10, p. 96; V8, p. 5]. In 2011 the code had over 300 000 lines [V9, p. 707]. The
2026 acknowledgements name three outside components: Nigel Redmon's biquad class for the equalisers, David Reid's
dr_libs for reading MP3, WAV and FLAC, and Steinberg's ASIO SDK [V6]. VA runs on Windows, and under Wine on Linux
[V8, pp. 3–4].

**Audio stack.** VA began on MME. The 2006 thesis documents `waveInOpen` with a `WAVEFORMATEXTENSIBLE` format, a
circular queue of prepared buffers, and an event that wakes the acquisition thread when the driver returns a buffer
[V11, pp. 31–44]. Since version 26, VA offers three engines: MME for legacy devices and for the functions that still
depend on it, WASAPI in shared or exclusive mode with event-driven capture and playback, and ASIO for acquisition,
generation, playback and recording [V3]. DirectSound and kernel streaming are not offered. Every instrument has two
channels, A and B, and under ASIO the user picks one channel pair [V3]. Input and output devices are chosen
separately, but the author recommends one full-duplex card so that the converters share a clock [V10, p. 21; V9,
p. 704]. No current maximum sample rate is stated; the 2008 paper says the rate is limited only by the card and lists
8-, 16- and 24-bit samples [V8, p. 2].

**Measurements.** VA has a dual-channel oscilloscope that reconstructs the band-limited waveform between samples; a
spectrum analyser with radix-2 FFT, the usual windows, 0, 50 or 75 % overlap, octave bands from 1/1 to 1/24, a zoom
FFT with 0.25–60 s observation time and a Goertzel filter bank at arbitrary frequencies; spectrogram, waterfall and
wavelet views; a frequency meter and counter; a true-RMS voltmeter; a level and sound-level meter; filters and
equalisers; a recorder and player; and type A and type B uncertainty estimates with a simulated input device for
Monte Carlo runs [V7; V10]. Distortion is THD over harmonics 2 to 10, THD+N as the residual after a fitted
fundamental is removed, SMPTE intermodulation (60 Hz with 7 kHz at about 4:1), and THD sweeps against frequency [V7,
distortion page]. Frequency response is measured with exponential sine sweeps after a loopback calibration of the
card, with white noise or with impulses [V7, frequency-response page]. Earlier versions formed the transfer function
as the ratio A/B of the device output and a loopback of the generator, so that the card's own response cancels [V11,
p. 150].

The ZRLC impedance meter drives the unknown impedance $Z_x$ through a known resistor $R_m$ and forms
$Z_x = R_m V_z / V_r$ from the FFTs of the voltage $V_z$ across the unknown and $V_r$ across the resistor. The test
tone sits on an FFT bin, the delay between the two channels is corrected by an integer-sample delay line plus a
fractional phase correction through a Hilbert filter, and the gain mismatch is calibrated by feeding one signal to
both inputs [V9, pp. 704–705]. VA has no pulse-height mode.

**Automation and files.** VA has no documented automation interface: no COM, DDE, scripting or command-line control.
Results leave as CSV, text and PNG files; input and output calibrations are stored as `.cal` and `.outcal` files and
frequency compensations as `.cmp` curves [V7; V8, p. 5].

**Choices worth reusing.** The coherent impedance measurement with its calibrated two-channel delay and gain [V9]; the
decision to show the loopback distortion beside the device distortion instead of subtracting spectra, which VA gave up
because the two contributions add or cancel with phase [V7, distortion page]; and a simulated input device that tests
the analysis without hardware [V7, uncertainty page].

## 4. ARTA, STEPS and LIMP

ARTA is the reference program for loudspeaker and room measurements with a sound card, and its manuals explain the
measurement theory and the timing problem more fully than those of any other program in the survey.

**Maker, versions and licence.** ARTA ("Audio Real Time Analysis") is by Ivo Mateljan, earlier of the electroacoustic
laboratory of the Faculty of Electrical Engineering in Split, trading as ARTALABS in Kaštel Lukšić, Croatia [A1].
ARTA, STEPS (stepped-sine response and distortion) and LIMP (impedance and Thiele–Small parameters) are all at version
1.9.8, dated December 2024 on the manuals' title pages [A5, p. 1]. The author ended development in March 2024 after
more than twenty years, key sales stopped on 30 March 2024, and in December 2024 the programs became freeware, with
support only for earlier licence holders [A1; A3]. From 2006 to 2024 ARTA was shareware at €79 for a personal and
€149 for a commercial licence, and the unregistered program worked fully except for loading and saving files [A10].
The freeware is closed source, and the download page forbids copying or re-using any part of the software or the
manuals without the author's written permission [A2].

**Software stack.** ARTA is a 32-bit Windows program, built with Visual Studio 2008 and, from version 1.8.1, Visual
Studio 2013 [A3, entry of 28 May 2014]. The language and GUI framework are not stated. It runs on Windows 7 to 11,
and on Linux and macOS only through Wine or CrossOver [A2]. FFTs run in 64-bit floating point [A3].

**Audio stack.** ARTA offers two driver types: "WDM", which is the Windows multimedia wave interface that the 2005
manual calls WMME, and ASIO, added in version 1.7.0 in 2010 [A5, §1.4, p. 14; A3]. The author recommends ASIO on
Windows 7 and later [A2]. For the WDM path the manual asks the user to set the Windows default format to floating
point at the card's native rate, because the operating system converts the native resolution to floating point for
mixing and may convert the sample rate [A5, pp. 15–16]; the FAQ adds that such conversion leaves the anti-alias filter
at the hardware rate [A4]. ARTA always works with two inputs and two outputs; under ASIO the user chooses a channel
pair, and input and output must be on one card [A5, §1.4.2, p. 18]. Sample rates reach 192 kHz in the
impulse-response and STEPS dialogs and 96 kHz in the spectrum analyser and in LIMP [A5, pp. 28 and 84; A6, p. 22; A7,
p. 22].

**Measurement modes and timing.** ARTA's modes are built around the missing synchronisation of Section 1. In
dual-channel mode the left input records the stimulus through a probe and the right input the device output, and the
response is the estimator $H_1(f) = \langle S_{xy}(f)\rangle / \langle S_{xx}(f)\rangle$, where $S_{xy}$ is the
cross-spectrum of stimulus $x$ and response $y$, $S_{xx}$ the stimulus auto-spectrum and $\langle\cdot\rangle$ an
average over blocks; ARTA also shows the coherence [A5, §3.1, p. 59; §3.2, p. 60]. The
converters' responses cancel in the ratio, and time zero is found automatically [A5, p. 92]. In single-channel mode
the generated signal stands in for the stimulus, so the estimate carries the converters' response, and because the
Windows driver does not keep playback and recording synchronous, phase and absolute delay cannot be measured [A5,
§3.4, p. 63; A4]. A semi-dual mode loops the right output to the right input as a pure timing reference [A5, p. 8].
Delays are found to one sample from the peak of the generalised cross-correlation [A5, §4.5, p. 75]. The card must be
full duplex with one clock for ADC and DAC [A5, p. 6]; the author's 2003 paper shows that different input and output
rates in a single-channel system put a time-compressed image of the sweep at the start of the impulse response,
while a dual-channel system is free of it [A8, p. 9].

**Measurements.** Impulse responses come from periodic noise (random-phase multisines with a crest factor below
10 dB), linear or logarithmic sweeps treated as non-periodic excitation of an $H_1$ analyser, maximum-length sequences
(MLS) through the Hadamard transform, or external excitation; the author judges MLS inferior with ordinary sound
cards [A5, §5, pp. 81–88]. His papers give the background for these choices, from the selection of excitation signals
for room measurements [A9] to a comparison of complete measuring systems [A8]. The FFT analyser gives THD and THD+N, intermodulation by the SMPTE/DIN, CCIF and IEC
MD/DFD methods, multitone total distortion plus noise, and harmonic distortion against frequency from the images of a
logarithmic sweep [A5, §2, pp. 26–57; §6.1.8, pp. 104–107]. Room parameters follow ISO 3382 (T20, T30, EDT, C50,
C80 and others, from Schroeder integration), speech intelligibility follows IEC 60268-16 and directivity IEC
60268-21 [A5, §§7–9]. STEPS heterodynes the response at each frequency step through a Kaiser window and claims at
least 30 dB more dynamic range than the FFT methods, at the cost of speed [A6, pp. 3–5]. LIMP finds the impedance from
a series reference resistor $R$ as $Z = R/(U_1/U_2 - 1)$, where $U_1$ is the voltage across resistor and load and
$U_2$ the voltage across the load, and its calibration models the card's input impedance [A7, §2.1, p. 4; §4.7,
pp. 27–28]. Calibration maps digital full scale to volts for each input and output and holds only while the mixer
controls stay untouched [A5, §1.5, pp. 19–21].

**Automation and files.** ARTA has no automation interface; the only documented route is a third-party AutoIt
script that sends keystrokes [A11]. Its binary formats (`.pir` impulse responses, `.hsw` STEPS data, `.lim`
impedance) are documented in C syntax, and it exports WAV, CSV, FRD, ZMA and MLSSA files [A5, §4.6, pp. 76–78].

**Choices worth reusing.** The reference channel with $H_1$ and coherence; periodic random-phase noise with
frequency-domain averaging over fresh random phases, which the author found the most effective averaging [A8, p. 10];
documented binary formats; and LIMP's model of the card's input impedance. To avoid: the fixed two-channel design, the
missing automation interface, and a closed 32-bit binary whose future depends on Windows keeping 32-bit support [A3].

## 5. Daqarta

Daqarta is the most instrument-like program in the survey, with a continuously computed signal generator and a macro
language that reaches every control, and it shows how far MME and 16-bit samples can be pushed.

**Maker, versions and licence.** Daqarta ("Data AcQuisition And Real-Time Analysis") comes from Interstellar
Research, whose EULA is governed by Michigan law and whose chief engineer, Bob Masta, writes its articles [D3; D1]. A
DOS version for sound cards and laboratory boards appeared in 1997, Daqarta for Windows 3.00 on 1 January 2007, and
the current version is 12.0.0 of 15 February 2026 [D4]. Since version 12 the program is entirely free: there is no
trial period, and every former Professional feature is enabled [D2]. Before, all features ran for 30 days or 30
sessions, after which sound-card input and the Professional features needed a USD 29 personal or USD 99 professional
licence; these amounts are now suggested donations [D1]. The program is closed source; the EULA forbids reverse
engineering and allows redistribution only as the unaltered setup file and not for profit [D3].

**Software stack.** The site never states the language. The author's signed Usenet posts of 2009 and 2011 say his
project is written in MASM32 assembly with no libraries beyond the Windows API, and the 2009 thread describes the
64-bit Windows crash that Daqarta 5.00 fixed, which ties the posts to Daqarta [D12; D5]. The bundled remote-control
helpers ship with assembly source [D10]. Daqarta is a 32-bit program for Windows XP to 11.

**Audio stack.** Daqarta uses the WinMM wave functions; the 5.00 release notes describe a workaround for a Windows XP
bug in `waveInGetPosition` and `waveOutGetPosition` [D5], and no other interface is mentioned anywhere. Samples are 16
bits in both directions [D8], with two inputs and up to eight outputs. The rate buttons run from 11.025 to 192 kHz,
and the help warns that Windows accepts a rate above the device's setting by resampling silently, and that Windows
cannot report the true rate, which Daqarta calibrates against a reference with its frequency counter [D7]. Because
Windows does not align input and output, Daqarta starts the two streams in a set order, restarts them after a short
delay, and calibrates the remaining "duplex delay" through a loopback cable with a pulse train, separately for each
sample rate and channel combination; drift cannot be corrected, and the author's preferred practice is to loop the
stimulus back to one input, since the two inputs are always sample-aligned [D6; D13]. Every display frame and every
FFT has 1024 samples.

**Measurements.** The generator computes its output continuously with 0.0001 Hz frequency and 0.05° phase
resolution, and any stream can modulate any other; it makes bursts, sweeps, noise and arbitrary waves. The analysis
side has a 1024-point FFT with six windows, a spectrogram, a voltmeter, a reciprocal frequency counter with
interpolated crossings, a sound-level meter, synchronous waveform averaging with artifact rejection, a post-stimulus
time histogram, and an LCR meter with open and short calibration. THD and intermodulation are macro programs: with the
test tone locked to an FFT bin (984.375 Hz instead of 1 kHz) the digital floor is 0.0012 % THD+N and 0.0002 % THD,
against 0.1335 % and 0.018 % for an arbitrary 1 kHz tone under a Blackman-Harris window [D9]. The amplitude histogram
sorts all samples into 512 bins and is not a pulse-height spectrum, and the frame-based processing does not guarantee
gapless coverage of the input [D11].

**Automation and files.** Every control has a macro name, and the macro language has conditionals, loops,
variables, eight 1024-point arrays, file and serial-port access, dialogs and up to 16 tasks that run on every display
update [D14]. Other programs send macro text through the Windows `WM_COPYDATA` message, and the DqaCmd command-line
tool runs one macro and returns an exit code [D10]. The `.DQA` format extends RIFF WAV with calibration data and
notes.

**Choices worth reusing.** Bin-locked test tones for distortion, which lower the floor by two orders of magnitude in
the author's own numbers [D9]; continuous synthesis; a layered calibration from relative gain steps to absolute volts
to user units; and a script name printed in every control's help topic. To avoid: 16-bit samples, a fixed 1024-point
FFT, and event processing that is tied to display frames.

## 6. Room EQ Wizard

REW is the most widely used of the free programs and the only one with a documented remote-control interface, and
its timing references and clock-drift correction are the clearest example of measuring with separate input and output
devices.

**Maker, versions and licence.** REW (Room EQ Wizard) is written by John Mulcahy and was first released in 2004
[R11, slide 2]. The release version is 5.31.3 of 25 July 2024; development continues in the 5.40 betas, beta 155
being dated 6 December 2026 [R1; R4]. The EULA allows use without charge for personal, educational and commercial
purposes, forbids distributing copies without the author's consent and forbids reverse engineering; the source is
closed [R3]. The only paid part is a one-time Pro upgrade (USD 100, £76 or €87), which unlocks multi-input capture,
speech transmission index (STI) and future Pro features [R2], and which is also needed to make automated sweep
measurements through the API [R9].

**Software stack.** REW is a Java Swing application with the FlatLaf look and feel, about 270 000 lines in 2022
[R6; R11, slide 23]. The release bundles a private Java 8 runtime (Azul Zulu) and the beta Java 17 [R5; R4]. The
help names JTransforms for FFTs, Martin Roth's JAsioHost (LGPL) for ASIO, and Pavel Hofman's csjsound-provider
(GPL-2.0 with Classpath exception, a Java Sound provider backed by a WASAPI library written in Rust) for WASAPI
exclusive mode and ALSA [R6; L10; L11].

**Audio stack.** On Windows REW offers Java drivers or ASIO [R7]. Plain Java Sound is OpenJDK's DirectSound back
end [R12] and is limited to 16-bit stereo up to 192 kHz; the csjsound provider adds devices prefixed `EXCL:` that open
WASAPI in exclusive mode at the channel counts and rates the hardware supports, probed up to 1536 kHz [R7,
calsoundcard page]. ASIO goes through JAsioHost, with one driver for input and output, at up to 1536 kHz [R7]. On
macOS (Core Audio through Java) and Linux (ALSA) only Java drivers exist, and on Windows MME, WASAPI shared mode and
kernel streaming are reachable only through FlexASIO or ASIO4ALL [R7]. REW does not trust the driver's latency. A
loopback timing reference, or an acoustic one (a sweep from 5 to 20 kHz lasting about 700 ms, played from a reference
loudspeaker), fixes time zero. With separate input and output devices, a second timing signal at the end of the sweep,
or the loopback, measures the clock mismatch between the two devices, which REW corrects up to 1500 ppm and flags
above 250 ppm as a likely sign of dropouts [R8; R5].

**Measurements.** Measurements are logarithmic sine sweeps of 64k to 4M samples with deconvolution, giving the
impulse response with harmonics 2 to 9 separated in time; for the deconvolution the author points to Müller and
Massarani's paper on transfer-function measurement with sweeps [R8]. The real-time analyser has FFTs of 8k to 4M
points and 1/1- to 1/48-octave bands, coherent and cross-correlation averaging, THD up to the 50th harmonic, THD+N,
SNR, ENOB, intermodulation by the SMPTE, DIN, CCIF and AES17 methods, multitone distortion plus noise, and stepped
sine with each test frequency on an FFT bin [R10]. REW measures impedance as
$Z = R_\mathrm{sense}\,V_\mathrm{right}/(V_\mathrm{left} - V_\mathrm{right})$ with open, short and reference-resistor
calibration [R13], fits Thiele–Small parameters, computes room parameters to ISO 3382, STI (Pro), waterfalls and
spectrograms, and generates equaliser filters.

**Automation and files.** The REST API, added in 5.40 beta 1 of 31 December 2023, listens on localhost port 4735 and
is described by an OpenAPI specification served with swagger-ui; arrays travel as Base64-coded big-endian 32-bit
floats, calls can block until done or report through webhooks, and REW can run without its window [R9; R4]. All read
(GET) methods work without Pro [R9]. Measurements are stored as `.mdat`, an undocumented binary format; text exports
are FRD-compatible, impulse responses export as WAV, and imports include ARTA's `.pir` files.

**Choices worth reusing.** Pluggable audio back ends behind one interface, timing taken from a measured signal
rather than from the driver, clock-drift correction with limits that treat implausible values as dropouts, and an
OpenAPI-described local API. To avoid: offering the 16-bit DirectSound path as a default device, and an undocumented
file format.

## 7. Theremino MCA and the other sound-card pulse-height analysers

Theremino MCA is the most widely used sound-card MCA and the only program in this survey with published source, so its
code shows exactly what a sound-card MCA does with the samples and where it is weak.

**Maker, versions and licence.** Theremino MCA belongs to the Italian Theremino System; its manual is signed by Livio
of the Theremino team [T4, p. 24]. The latest version is 7.4 of 8 April 2024, and the team still answers questions on
its blog in 2026 [T1; T8]. The program and its source code are free downloads (zip archives of 19.7 and 24.5 MB)
[T1]. The licence statements conflict: the legal notice on the download and copyright pages puts the software under
the GNU GPL, version 3 or any later version; the same copyright page calls the main components open source under
Creative Commons BY-SA 3.0 for study purposes and says the site's content may be used freely, even commercially; and
the site's sidebar says the applications carry no copyright [T2]. For reuse of the code, GPL-3.0-or-later is the
conservative reading.

**Software stack.** The only source readable online is a snapshot of version 6.2 from December 2013 [T3]. It is
VB.NET from Visual Basic 2008 Express, for .NET Framework 3.5 and x86 only, with a Windows Forms interface drawn with
GDI+. Version 7.4 runs on Windows XP to 10, and through Wine on Linux and macOS [T1].

**Audio stack.** Capture uses MME through the program's own declarations of the WinMM functions: `waveInOpen` with no
callback and no flags, six buffers of about 21 ms polled by a 10 ms multimedia timer, 16-bit mono only, at 44.1 to
768 kHz [T3, `Class_AudioIn.vb` line 76; `Class_WaveRecorder.vb` lines 65–94]. waveIn errors are ignored on purpose,
lost buffers are not detected, and the elapsed time comes from a one-second user-interface timer instead of the
sample count, so lost audio lowers the displayed count rate without notice [T3, `Module_WaveNative.vb` lines 54–58;
`Form_Main.vb` line 1311].

**Pulse processing.** Every local maximum of the signal is a candidate, examined 500 samples behind the newest sample
so that the program can look ahead. Two adjacent windows before the peak give two baseline means, from which the
baseline under the peak is extrapolated; a pulse is rejected when the baseline slope, the noise in the windows or the
baseline shift exceeds a set percentage of its height, or when a larger sample follows within 200 µs [T3,
`Class_WaveRecorder.vb` lines 176–269; T4, pp. 9–10]. The height is the largest sample minus the extrapolated
baseline, without interpolation, fitting or digital shaping [T3, lines 277–281]. There is no dead-time or live-time
correction; the rate shown is accepted pulses per wall-clock second [T4, p. 7]. The energy scale is one gain slider
with zero offset, plus an optional eight-band linearising spline [T3; T4, p. 18]. A pulse viewer shows accepted and
rejected pulses with the reason for each rejection, the program's best tool for tuning a front end [T4, p. 19].

**Front end and sample rate.** The documents ask for pulses at least 100 µs wide, because narrower pulses ring through
the sound card's anti-alias filter, and recommend 192 kHz [T4, p. 19; T5, p. 6; T6, p. 15]. The team's photomultiplier
adapter stretches the 3–5 µs pulse with two RC stages of about 100 µs and a pole-zero network, and couples it to the
card's microphone input through a high-pass of a few kilohertz that makes the pulse bipolar, so that the baseline does
not move with the count rate [T7, pp. 11 and 32; T5, pp. 11–12]. Two hardware facts limit the 192 kHz advice. The team
has since stated that the CM108 USB codec it recommended samples at 48 kHz only [T8, comments of 5 Nov and 16 Dec
2024]. The Gammaspectacular GS-PRO-V5 brochure lists 48 to 384 kHz sampling on its cover but a 48 kHz, 16-bit ADC in
its specification table [T9, pp. 1–2]. A rate above the codec's own is produced by resampling and adds no bandwidth.

**The other sound-card MCA programs.** Table 3 lists them. BecqMoni shows the alternative to Theremino's peak sample:
it takes the height from the dot product of each window with an averaged ideal pulse shape, a matched filter, accepts
the pulse when its Pearson correlation with that shape exceeds 0.6, opens the device with `WAVE_FORMAT_DIRECT`, and
corrects the live time with the non-paralysable formula $T(1 - n\tau)$ [T11]. ImpulseQt (MIT licence) is the simplest
open code to read: a PyAudio stream, 51-sample windows, a template averaged from 500 pulses, a shape-distortion
score, a two-channel coincidence mode and calibration with up to five points; it ignores input overflows and restarts
its window at each 4096-sample chunk, so pulses near chunk edges, about 1.2 % of the time, are not examined [T12].

*Table 3. Other programs that use a sound card as an MCA, as read on 7 December 2026 [T11–T14].*

| Program | Maker | Licence | Stack and audio | Latest version | Pulse height and timing |
|---|---|---|---|---|---|
| PRA (Pulse Recorder and Analyzer) | Marek Dolleiser | Free, closed source, no licence text | Not stated publicly; Windows XP and later, Wine | 25.0.2.4 (28 Feb 2026) | Shape recognition that rejects badly formed pulses; up to 32 000 bins |
| BecqMoni (active fork Am6er/BecqMoni) | Originally "kabuworkman"; fork by Am6er | GPL v2 | C#, .NET Framework 4.8, Windows Forms; WinMM waveIn with `WAVE_FORMAT_DIRECT`, 16–32 bit mono | 2026.12.02.01 (2 Dec 2026) | Matched-filter height, Pearson shape test, live time $T(1-n\tau)$; wall-clock time |
| ImpulseQt | Steven Sesselmann, Gammaspectacular | MIT (older Impulse: GPL v3) | Python, PySide6; PyAudio (PortAudio), 16 bit, 192 kHz default | 3.3.1.0 (30 Nov 2026) | Peak-to-peak in a 51-sample window, template distortion score, coincidence mode; overflows ignored |
| GammaLab | I. Pelupessy | GPL v3 | Python; sounddevice or SoundCard, float32 mono, 48 kHz | 0.8.3 (7 Jan 2024), dormant | Threshold crossing, maximum between crossings, no baseline; reports overflows and sample time against wall clock |

## 8. ROGA Instruments' freeware page and its USB audio interfaces

The ROGA page matters here less for its software than for ROGA's DC-coupled USB audio interfaces, which suit both an
analyser and an MCA, and because it shows where Visual Analyser and ARTA are redistributed.

On 7 December 2026 the page https://roga-instruments.com/fft-spectrum-analyzer-freeware/ no longer offers freeware; it
advertises ROGA's NVH analysis software and its 384 kHz USB audio data-acquisition cards [G1]. Internet Archive
captures show that from 2021 it redistributed Visual Analyser (VA 2021 R1, later VA 25), and by February 2026 also
ARTA and ROGA's own recorder, RogaREC [G1, captures of 15 April 2021, 27 March 2023 and 9 February 2026]. These
downloads now sit on ROGA's "DAQ Software Freeware" page: RogaREC, a recorder for any sound card that saves TEAC
TAFFmat files; a copy of the VA installer; and an infrasound and hum analysis script for SciLab by Edwin Krasser [G2].
RogaREC's licence text, language and audio interface are not stated.

ROGA's own analysis software, NVH Analyzer Pro with the NVH-FFT and NVH-IMP modules, is commercial (€7200 for the two
modules [G7]), runs on Windows 10 or 11, is licensed with a USB dongle from November 2026, and uses ASIO for its audio
hardware [G3, p. 1; G4]. The hardware is the useful part for a home-built program. RogaDAQ2 has two 24-bit channels at
48 kHz, switchable AC or DC coupling (DC to 24 kHz within ±0.05 dB) and an IEPE sensor supply [G6]. RogaDAQ 384 has
two channels at up to 384 kHz, AC or DC coupling (DC to 120 kHz within ±0.3 dB and to 160 kHz within ±3 dB),
galvanic isolation and IEPE supply [G5]. Both appear to the computer as standard USB audio devices and need no driver
[G5; G6]. Visual Analyser's DC input and output were added for the RogaDAQ2 [V10, p. 218].

## 9. Other analysers, and open-source code worth reading

The open programs in this section are the ones whose code a new program can learn from directly; the closed ones mark
the commercial state of the art. Table 4 lists them.

*Table 4. Other sound-card analysers, as read on 7 December 2026 [O1–O12].*

| Program | Licence | Open source | Language and GUI | Audio interface | Latest version |
|---|---|---|---|---|---|
| Friture | GPL-3.0 | Yes | Python, PyQt6 with QML | PortAudio through python-sounddevice and rtmixer | 0.54 (14 Sep 2025) |
| Open Sound Meter | GPL-3.0 (desktop) | Yes | C++17, Qt 5.15 QML | Own WASAPI, ASIO, Core Audio and ALSA back ends | 1.5.2 (17 Sep 2025) |
| Audacity (input/output example) | GPL-3.0, most files GPL-2.0-or-later | Yes | C++, Qt/QML in version 4 | PortAudio; ASIO in official Windows builds since 3.7.9 | 4.0.2 (2 Nov 2026) |
| HiFiScan | BSD-2-Clause | Yes | Python, PyQt6 | PortAudio through python-sounddevice | 1.5.2 (last change Nov 2023) |
| MATAA | GPL-3.0-or-later | Yes | MATLAB or Octave toolbox | PlayRec or TestTone (PortAudio), ASIO on Windows | not stated |
| QA40x application with PyQa40x and QA40xPlot | Application free and closed; PyQa40x and QA40xPlot MIT | Clients only | Python (PyQa40x), C# WPF (QA40xPlot) | Dedicated USB analyser hardware, REST interface on localhost:9402 | 1.224 (7 Oct 2026) |
| Soundcard Oscilloscope (C. Zeitnitz) | Free for private and educational use, commercial licence | No | LabVIEW | Author's WaveIO library, ASIO supported | 1.47 |
| Spectrum Lab (DL4YHF) | Freeware, no commercial licence | No | C++, Borland C++Builder | MME, ASIO, plug-in I/O libraries | 3.1 b3 (26 Jul 2025) |
| RightMark Audio Analyzer | Freeware | No | Not stated | MME, WASAPI exclusive, ASIO, kernel streaming (PRO) | 6.4.5 (21 Jul 2018) |
| Multi-Instrument (Virtins) | Commercial, USD 39.95–499.95 | No | Not stated | MME; ASIO in Pro | 3.9.17 (23 Jul 2026) |
| SpectraPLUS-SC | Commercial, USD 495–1295 | No | Not stated | MME, ASIO | 5.3.3.5B (4 Jun 2026) |
| Smaart v9 | Commercial, USD 1299 perpetual or USD 399 subscription | No | Not stated | ASIO or WDM; Core Audio | 9.6.4 |

Two open programs are worth reading closely. Open Sound Meter is a dual-channel FFT analyser with its own WASAPI,
ASIO, Core Audio and ALSA back ends; its transfer function averages per-frame ratios of measurement and reference, its
impulse response is the spectral division of the two with a −140 dB floor, and it computes coherence over 21 frames
[O2, `src/source/measurement.cpp`, `src/math/deconvolution.cpp`, `src/math/coherence.cpp`]. Friture is a real-time
analyser on PortAudio with a GCC-PHAT delay estimator [O1, `friture/audiobackend.py`,
`friture/signal/correlation.py`]. Audacity's official Windows builds carry ASIO since version 3.7.9 of September 2026,
after the ASIO SDK gained its GPL option (Section 10) [O3].

Open code for the core methods exists in permissively licensed libraries: exponential sweeps and regularised
deconvolution in pyfar (MIT; `pyfar/signals/deterministic.py`, `pyfar/dsp/dsp.py`) [O10], maximum-length sequences
and notch filters in SciPy (BSD-3-Clause; `scipy.signal.max_len_seq`, `scipy.signal.iirnotch`) [O11], THD and THD+N
in endolith's waveform_analysis (MIT; `waveform_analysis/thd.py`) [O12], and multitone distortion with a reference
channel in MATAA (GPL-3.0-or-later; `mataa_measure_multitone.m`) [O5].

## 10. Libraries and licences for a home-built program

A new program sits on an audio library, and the library decides which interfaces of Section 1 the program can reach,
whether capture gaps reach the program, and which licence the program can carry. Figure 3 and Table 5 compare the
libraries that the survey documents fully.

![Figure 3](figures/library_matrix.png)

*Figure 3. Audio libraries against the Windows interfaces of Figure 1, other operating systems, and two points that
matter for measurement: whether a WASAPI capture discontinuity reaches the program, and whether the licence is
permissive. A half-filled circle marks ASIO that must be switched on at build time with the SDK fetched separately
(PortAudio), ASIO through a bundled prebuilt library whose licence basis is not stated (python-sounddevice), or a
backend without its macOS counterpart (NAudio's ALSA package). Drawing: `scripts_archive/fig_library_matrix.py`.*

*Table 5. Audio libraries, as read on 7 December 2026 [L1–L7].*

| Library | Licence | Language | Windows interfaces | ASIO | Latest release |
|---|---|---|---|---|---|
| PortAudio | PortAudio licence (MIT-style) | C | MME, DirectSound, WASAPI including exclusive, WDM-KS, ASIO | Optional; the SDK is downloaded at build time | 19.7.0 (6 Apr 2021); master active |
| python-sounddevice | MIT | Python | Through PortAudio | Prebuilt ASIO library included, switched on by the user | 0.5.6 (17 Aug 2026) |
| RtAudio | RtAudio licence (MIT-style) | C++ | DirectSound, WASAPI shared only, ASIO | 2013 SDK host files in the repository | 6.0.1 (1 Aug 2023); master active |
| JUCE | AGPL-3.0 or commercial (free Starter tier up to USD 20 000 revenue) | C++ | WASAPI including exclusive, DirectSound, ASIO | SDK headers bundled since 8.0.11 | 9.0.6 (19 Nov 2026) |
| miniaudio | Public domain (Unlicense) or MIT No Attribution | C | WASAPI including exclusive, DirectSound, WinMM | None | 0.11.26 (31 Oct 2026) |
| NAudio | MIT | C# (.NET 9) | WASAPI including exclusive and raw, WinMM, DirectSound, ASIO | Own C# binding of the driver interface | 3.3.0 (19 Oct 2026) |
| cpal | Apache-2.0 | Rust | WASAPI, ASIO | Optional; SDK downloaded at build time | 0.18.2 (16 Aug 2026) |

**What the libraries do with gaps.** PortAudio's WASAPI code calls `GetBuffer` without asking for the device position
or the QPC time and never reads the buffer flags, so a WASAPI discontinuity does not reach the program; its MME and
kernel-streaming code do set an input-overflow flag, and its ASIO code has the sample-position check disabled [L1,
`src/hostapi/wasapi/pa_win_wasapi.c`, `src/hostapi/wmme/pa_win_wmme.c`, `src/hostapi/asio/pa_asio.cpp`].
python-sounddevice inherits this. RtAudio maps the WASAPI discontinuity to its input-overflow flag but opens WASAPI in
shared mode only and inserts its own resampler [L3]. JUCE counts WASAPI discontinuities in its xrun counter and counts
ASIO overloads [L4]. miniaudio recovers from discontinuities internally and reports them only in debug builds [L5].
NAudio hands every packet's flags, device position and QPC time to the program [L6].

**The ASIO SDK licence.** Until October 2025 the ASIO SDK was available only under Steinberg's proprietary agreement.
Since SDK 2.3.4 of 15 October 2025 it is dual-licensed [S1; S5, licence file]. Under the proprietary agreement 2.0.5
the SDK is free of royalties, but the agreement must be countersigned by Steinberg before any distribution, free
betas included, and it carries notice and logo duties; individuals may sign [S6; S4; S3]. Under the GNU GPL version 3,
named without "or later", no agreement is needed, but a distributed program that contains the SDK is released under
GPLv3, with its source [S2; S5, licence file]. Steinberg's trademark rules apply under both: "ASIO" may not appear in a
product or company name, and credits must carry Steinberg's registered-trademark sentence [S2; S5, usage guidelines,
§15]. Steinberg's FAQ also holds that the proprietary terms apply to any program that talks to ASIO drivers, which
questions clean-room bindings such as NAudio's; whether that holds legally is not assessed here [S4, item 03.2].

**Universal ASIO drivers.** ASIO4ALL (freeware, by Michael Tippach) uses kernel streaming and resamples between 44.1
and 48 kHz automatically when it is opened at 44.1 kHz on a device that lacks that rate [L8]. FlexASIO (MIT) is an
ASIO driver built on PortAudio; it passes samples unchanged only with WASAPI exclusive mode or kernel streaming and
matching sample formats [L9].

## 11. What the survey suggests for a home-built analyser and MCA

Each of the following points comes with the estimate that sizes it. The design choices themselves are left open.

### 11.1 The audio path

For the analyser, the survey's programs agree that a reference input beats any trust in driver timing (ARTA,
Daqarta, REW and VA all use one; Sections 3 to 6). For the MCA, the decisive property is the third column of Table 1:
only WASAPI (shared or exclusive), kernel streaming and ASIO tell the program that samples were lost, and of the
libraries in Table 5 only RtAudio, JUCE and NAudio pass a WASAPI discontinuity on. A Python program on
python-sounddevice or PyAudio inherits PortAudio's blind spot on WASAPI (Section 10). WASAPI exclusive mode also avoids
the engine's resampling and effects without the ASIO licence question. On the other hand, ASIO starts input and output
together, and a program that ships the ASIO SDK is either GPLv3 or under Steinberg's countersigned agreement.

### 11.2 Input and output on separate clocks

Two devices with clocks that differ by a fraction $\delta$ slip against each other by

$$
\Delta t = \delta\,T \tag{1}
$$

over a record of duration $T$. For a sweep of 262 144 samples at 48 kHz, $T = 5.46$ s; with $\delta = 100$ ppm,
$\Delta t = 10^{-4} \times 5.46\ \mathrm{s} = 0.55$ ms, or 26 samples. That smears the impulse response, which is why
REW measures and corrects the mismatch (Section 6) and ARTA requires one clock for both converters (Section 4).

### 11.3 Count rates from the sample count

The time an analyser has actually observed is the number of samples it received, $N_\mathrm{rx}$, divided by the
sample rate $f_s$:

$$
T_\mathrm{obs} = \frac{N_\mathrm{rx}}{f_s}. \tag{2}
$$

A program that divides its counts by wall-clock time $T_\mathrm{wall}$ instead, as Theremino MCA does (Section 7),
reports a rate too low by the factor $T_\mathrm{obs}/T_\mathrm{wall}$ whenever buffers are lost. Counting $N_\mathrm{rx}$
from the device positions of WASAPI or ASIO (Section 1) gives $T_\mathrm{obs}$ directly, and a jump in the device
position marks the gap. Dead time, the time after each pulse in which no other pulse can be measured, is then
subtracted from $T_\mathrm{obs}$ to give the live time.

### 11.4 Pulse width and pile-up

A sound card's anti-alias filter forces pulses of tens to hundreds of microseconds (Section 7), and wide pulses pile
up. If a pulse needs a time $\tau_w$ free of other pulses on each side, and pulses arrive at random at a rate $n$, the
fraction of clean pulses is

$$
P_\mathrm{clean} = e^{-2 n \tau_w}. \tag{3}
$$

With $\tau_w = 50$ µs and $n = 1000$ counts/s, $P_\mathrm{clean} = e^{-2 \times 1000 \times 50 \times 10^{-6}}$, which
is $e^{-0.1} = 0.905$; at 10 000 counts/s it is $e^{-1} = 0.368$. With $\tau_w = 100$ µs the two values are 0.819 and
0.135.
A sound-card MCA therefore works best below a few thousand counts per second, which matches the 2500 counts/s that
Gammaspectacular gives for its GS-PRO-V5 [T9, p. 1].

### 11.5 Pulse height from samples

Theremino MCA takes the largest sample as the pulse height (Section 7). Its error depends on where the samples fall on
the pulse. Take a Gaussian peak $p(t) = h\,e^{-t^2/(2\sigma_t^2)}$ with height $h$ and width $\sigma = \sigma_t/T_s$ in
samples ($T_s$ is the sampling period), and let the nearest sample sit a fraction $\phi$ of a sample from the peak,
with $\phi$ uniform over $[-\tfrac12, \tfrac12)$ because pulses arrive at random. The largest sample then falls short
of $h$ by the fraction

$$
\epsilon(\phi) = 1 - e^{-\phi^2/(2\sigma^2)} \approx \frac{\phi^2}{2\sigma^2}. \tag{4}
$$

The worst case is $\phi = \tfrac12$. The mean and the spread follow from the moments of the uniform distribution,
$\langle\phi^2\rangle = 1/12$ and $\langle\phi^4\rangle = 1/80$, so that
$\mathrm{Var}(\phi^2) = 1/80 - 1/144 = 1/180$:

$$
\epsilon_\mathrm{max} \approx \frac{1}{8\sigma^2}, \qquad \bar\epsilon \approx \frac{1}{24\sigma^2}, \qquad \sigma_\epsilon \approx \frac{1}{2\sqrt{180}\,\sigma^2}. \tag{5}
$$

With the full width at half maximum $W = 2\sqrt{2\ln 2}\,\sigma = 2.355\,\sigma$ in samples, Eq. (5) becomes

$$
\epsilon_\mathrm{max} \approx \frac{0.693}{W^2}, \qquad \bar\epsilon \approx \frac{0.231}{W^2}, \qquad \sigma_\epsilon \approx \frac{0.207}{W^2}. \tag{6}
$$

A 100 µs pulse sampled at 48 kHz has $W = 4.8$ samples, so $\epsilon_\mathrm{max} = 0.693/4.8^2 = 3.0$ %,
$\bar\epsilon = 1.0$ % and $\sigma_\epsilon = 0.90$ %; the exact average over $\phi$ gives 2.96 %, 0.99 % and 0.89 %.
At 192 kHz, $W = 19.2$ samples and the three values fall to 0.19 %, 0.063 % and 0.056 %. Figure 4 shows the whole
range. The spread widens a spectral line. Treating it as an independent Gaussian contribution (an approximation,
since $\epsilon$ is one-sided and not Gaussian), a line of relative width $R$ becomes

$$
R' = \sqrt{R^2 + (2.355\,\sigma_\epsilon)^2}. \tag{7}
$$

For the 6.4 % line width that the Theremino FWHM study reports at 16 bits [T6, p. 14], 48 kHz sampling gives
$R' = \sqrt{6.4^2 + (2.355 \times 0.89)^2}\ \% = \sqrt{40.96 + 4.39}\ \% = 6.73$ %, and the line moves 1 % low. A parabola
through the three largest samples cuts the worst error at $W = 4.8$ to 0.37 % (Figure 4), and for a Gaussian a parabola
through the logarithms of the three samples is exact. For an asymmetric CR-RC⁴ pulse of the same width (time
constant of one sample, $W = 4.76$ samples) the largest sample is off by up to 3.07 %, the parabola by up to 0.86 % and
the logarithmic parabola by up to 1.1 %, so a fitted template or a digital shaping filter is the general cure; the
checks are in `scripts_archive/mca_pulse_estimates.py`.

![Figure 4](figures/peak_sample_error.png)

*Figure 4. How far the largest sample of a Gaussian pulse falls below its true peak (Eqs. 4–6), against the pulse's
full width at half maximum in samples, for a sampling phase uniform over one sample: worst case, mean and standard
deviation, and the worst error left by a parabola through the three largest samples. The dotted lines mark a 100 µs
wide pulse at 48 kHz and at 192 kHz. Drawing: `scripts_archive/fig_peak_sample_error.py`.*

### 11.6 Smaller points from the survey

- An AC-coupled input shifts the baseline with the count rate, which Theremino counters with bipolar shaping (Section
  7); a DC-coupled interface such as ROGA's (Section 8) removes the effect at its source.
- A sample rate above the codec's own is made by resampling and adds no bandwidth (Sections 5 and 7), so the true
  bandwidth should be measured, for example from the response to a short pulse.
- Bin-locked test tones lower the distortion floor by two orders of magnitude (Section 5).
- Recorded reference files make regression tests possible without hardware, as the Theremino team's WAV recordings do
  [T10], and counters of rejection reasons with a viewer of accepted and rejected pulses make a front end tunable
  (Section 7).
- A documented local API (REW, Section 6) and documented file formats (ARTA, Section 4) make a program usable from
  scripts.

## 12. A software MCA on a high-end USB audio interface

This section estimates how well a pulse-height analyser works when a commercial 24-bit, 192 kHz USB audio interface is
the digitizer and all pulse processing runs in software, for gamma spectroscopy with scintillators or germanium and for
X-ray fluorescence (XRF) with Si-PIN, silicon drift (SDD) and CdTe detectors. Two interfaces stand for the class:
Focusrite's Scarlett 2i2 4th generation and Topping's E2x2. The processing is not Theremino's largest sample
(Section 7) but the pole-zero-corrected trapezoid of commercial digital pulse processors [P1], whose noise, pile-up and
gain-drift budgets follow below. Throughout, every filter is named by where it runs: in analog hardware, in fixed
digital hardware inside the converter chip or the interface, or in the program on the PC.

### 12.1 Where each filter runs

Figure 5 shows the chain and Table 6 lists its stages. The distinction matters because only the software stages can be
changed: the converter's decimation filter and its DC-removal high-pass are digital, but they are fixed in silicon and
set how the analog pulse must be prepared and how long the software's trapezoid must be.

![Figure 5](figures/soundcard_mca_chain.png)

*Figure 5. The chain of a software MCA on a USB audio interface. Top row, hardware: the detector and preamplifier, the
prefilter board that the user builds (analog), the interface's analog input stage, and the converter chip and USB
firmware, whose filters are digital but fixed. Bottom row, software on the PC. The badge gives the verdict of Sections
12.3 to 12.8. Drawing: `scripts_archive/fig_soundcard_mca_chain.py`.*

*Table 6. The stages of the chain, where each runs and who sets it.*

| Stage | Where it runs | What it does | Set by |
|---|---|---|---|
| Charge-sensitive preamplifier | Analog hardware, detector side | Turns each charge into a step that decays with the feedback time constant, or stacks it until a reset | Detector maker |
| Prefilter board | Analog hardware, outside the interface | High-pass with pole-zero network that removes the preamplifier's slow decay or a reset preamplifier's staircase level; clamp against reset transients; gain that places the largest pulse at about half the positive full scale | User |
| Interface input stage | Analog hardware, inside the interface | AC coupling and a fixed or stepped gain | Maker; gain chosen by the user |
| Decimation filter | Fixed digital hardware in the converter chip | Band limit and alias rejection (Table 7) | Fixed |
| DC-removal high-pass | Fixed digital hardware in the converter chip | About 4 Hz at 192 kHz | Wired by the interface maker |
| Interface DSP and firmware | Fixed digital hardware in the interface | Scarlett: Clip Safe, Air Harmonic Drive, both unavailable at 192 kHz; Topping: up to +20 dB digital gain | User switches them off or to 0 dB |
| Capture | Software | WASAPI exclusive mode or ASIO; counts samples, detects gaps (Section 1) | User |
| Pole-zero correction | Software | $u[n] = x[n] - b\,x[n-1]$ with $b = e^{-1/(f_s\tau_d)}$ at sample rate $f_s$ turns each exponential tail of time constant $\tau_d$ back into a step | User |
| Low-pass | Software, optional | Removes the converter's shaped noise above about 45 kHz (Section 12.3) | User |
| Trapezoid and fast filter | Software | Height from the flat top; pile-up inspection | User |
| Baseline restorer | Software | Removes drift slower than the trapezoid, including the interface's AC coupling and the converter's 4 Hz high-pass | User |
| Gain stabiliser | Software | Tracks a reference line and rescales (Section 12.8) | User |

The pole-zero correction in software needs to undo only the high-pass in the prefilter, whose time constant
$\tau_d$ is comparable to the trapezoid. The interface's AC coupling and the converter's DC-removal filter have time
constants of 30–50 ms, a thousand times longer than the trapezoid, and the baseline restorer absorbs them.

### 12.2 What the two interfaces offer

The Scarlett 2i2 4th generation uses a Cirrus Logic CS5381 converter, identified from a board photograph [IF9]. For
the Topping E2x2 an AKM AK4621 codec is named by a review and a forum post but not shown in any photograph; its
datasheet figures match Topping's specifications and the measured response at 192 kHz [IF6; IF8]. Table 7 gives the
facts that decide their use as digitizers.

*Table 7. The two interfaces as pulse digitizers. Maker data from [IF1; IF2], converter data from [IF3; IF4],
measurements from [IF5–IF8] (secondary sources). The AK4621 column holds only if the identification is right.*

| Property | Scarlett 2i2 4th gen, CS5381 | Topping E2x2, AK4621 (probable) |
|---|---|---|
| Line input, maximum | +22 dBu, 13.8 V peak at minimum gain | +23.9 dBu, 17.2 V peak |
| Input impedance | 60 kΩ | 9 kΩ |
| Dynamic range, maker | 115.5 dB A-weighted | 115 dB A-weighted, at 96 kHz |
| Converter's own dynamic range | 120 dB A-weighted, 117 dB unweighted, at 48, 96 and 192 kHz | 115 dB A-weighted, at 48 kHz |
| Noise measured at 192 kHz (loopback, output converter included) | −110.4 dB unweighted, −111.5 dB A-weighted; flat to about 48 kHz, then +34 dB to 90 kHz | −108.0 dB A-weighted; rises above about 50 kHz by about 26 dB to 90 kHz |
| Decimation filter at 96 kHz | Passband 0.45 $f_s$ (43 kHz), stopband 0.68 $f_s$, 92 dB, delay 9/$f_s$ | Passband 43.7 kHz, stopband 53.0 kHz, 100 dB, delay 39/$f_s$ |
| Decimation filter at 192 kHz | Passband 0.24 $f_s$ (46 kHz), stopband 0.78 $f_s$ (150 kHz), 97 dB, delay 5/$f_s$ = 26 µs | Sharp: passband 87.0 kHz, stopband 106 kHz, 100 dB, delay 36/$f_s$ = 188 µs; short delay: 76.1 kHz, 141.1 kHz, 79 dB, 57 µs; which one Topping uses is unknown |
| DC-removal high-pass | 1 Hz at 48 kHz, so about 4 Hz at 192 kHz, set by a pin | 4.0 Hz at 192 kHz, switchable only in serial-control mode |
| Measured low-frequency corner | About 3 Hz | About 4.6 Hz |
| Gain control | Digitally controlled preamplifier in 1 dB steps | Analog potentiometer plus 0 to +20 dB digital gain |
| Converter's gain drift | ±100 ppm/°C typical; full scale is 1.13 times the analog supply voltage | 20 ppm/°C typical with the reference pin held at 5 V; full scale proportional to the reference |
| DSP in the path | Clip Safe and Air Drive, both unavailable at 176.4 and 192 kHz | None besides the digital gain |
| Windows driver | Focusrite ASIO and WDM | Topping ASIO |

Two points stand out. On the CS5381, 192 kHz brings no wider flat passband than 96 kHz (46 against 43 kHz), but a
shorter filter that rings less (Section 12.4) and noise that rises above 46 kHz, where the filter's transition band
lets the converter's shaped noise through. And neither maker states the gain stability of the whole interface; only
the converter datasheets give a drift (Section 12.8).

### 12.3 The converter's noise after the trapezoid

The converter adds noise of fixed level relative to its full scale, so its share of a line's width depends on how much
of the range the pulses use and on how long the trapezoid averages. A dynamic range $DR$, measured unweighted over a
bandwidth $B$ against a full-scale sine of peak $V_\mathrm{pk}$, gives the white one-sided noise density

$$
s_w = \frac{V_\mathrm{pk}}{\sqrt2}\,\frac{10^{-DR/20}}{\sqrt{B}} . \tag{8}
$$

A trapezoid of rise $\tau_r$ and flat top $\tau_f$, scaled so that its flat top equals the height of a step, answers
an impulse with $+1/\tau_r$ for a time $\tau_r$ and, a time $\tau_r + \tau_f$ later, with $-1/\tau_r$ for another
$\tau_r$; the integral of its squared impulse response is $2/\tau_r$, and Parseval's theorem with the two-sided density
$s_w^2/2$ gives the variance $s_w^2/\tau_r$ [P1]. The software pole-zero correction is the inverse of the prefilter's
high-pass, $|P(f)|^2 = 1 + 1/(2\pi f\tau_d)^2$; its added part is $(s_w^2/2)\int g^2\,dt/\tau_d^2$, where $g(t)$ is the
trapezoid's step response of height one, for which $\int g^2\,dt = 2\tau_r/3 + \tau_f$. Together,

$$
\sigma_h^2 = \frac{s_w^2}{\tau_r}\left[1 + \frac{\tau_r\,(\tau_r/3 + \tau_f/2)}{\tau_d^2}\right] , \tag{9}
$$

and if the highest energy of interest $E_\mathrm{max}$ is set at a fraction $h_\mathrm{max}$ of the positive full scale,
the converter widens every line by

$$
\mathrm{FWHM}_E = 2.355\,\frac{\sigma_h}{V_\mathrm{pk}}\cdot\frac{E_\mathrm{max}}{h_\mathrm{max}} . \tag{10}
$$

Only the positive half of the range is available, because the interface's AC coupling holds the baseline at zero.
For the Scarlett, the loopback measurement gives $DR = 110.4$ dB unweighted over 20 kHz [IF7], so
$s_w = V_\mathrm{pk} \times 0.707 \times 3.02\times10^{-6}/\sqrt{20\,000\ \mathrm{Hz}} = 1.51\times10^{-8}\,V_\mathrm{pk}/\sqrt{\mathrm{Hz}}$.
With $\tau_r = 20$ µs, $\tau_f = 40$ µs and a prefilter high-pass of $\tau_d = 100$ µs, the bracket of Eq. (9) is
$1 + 20 \times (6.67 + 20)/100^2 = 1.053$, so $\sigma_h = 1.51\times10^{-8} \times \sqrt{1.053}/\sqrt{20\times10^{-6}}\,V_\mathrm{pk} = 3.47\times10^{-6}\,V_\mathrm{pk}$
and $\mathrm{FWHM} = 2.355 \times 3.47\times10^{-6} = 8.2$ ppm of the positive full scale. Through Eq. (10), with 3 MeV at
half scale ($E_\mathrm{max}/h_\mathrm{max} = 6$ MeV) that is 49 eV; with 40 keV at half scale, 0.65 eV.

The noise is not white at 192 kHz. Integrating the measured shape, flat to about 48 kHz and 34 dB higher at 90 kHz,
through the trapezoid's $|H(f)|^2$ and the pole-zero term raises the Scarlett's share to 33 ppm at a 20 µs rise and to
about 150 ppm at 5 µs, because the trapezoid's sidelobes reach into the rise. A second-order 40 kHz low-pass in
software before the trapezoid takes it back to 10 ppm at 20 µs (Figure 6). For the Topping the figures are 15 ppm
white, 30 ppm with the measured shape and 15 ppm with the low-pass. In energy, 33 ppm is 200 eV with 3 MeV at half
scale and 2.6 eV with 40 keV at half scale; 10 ppm is 61 eV and 0.8 eV. The converter therefore lies one to three orders
of magnitude below the line widths of every detector considered here, and the shaping time can be chosen for the
detector and the count rate alone.

![Figure 6](figures/converter_noise_share.png)

*Figure 6. The converter's share of a line's width (Eqs. 8–10), as FWHM in ppm of the positive full scale, against the
trapezoid's rise time at 192 kHz, for the two interfaces with the noise shapes measured in loopback [IF7; IF8],
without (solid) and with (dashed) a 40 kHz software low-pass before the trapezoid; flat top 40 µs, pole-zero
correction for a 100 µs prefilter high-pass. The dotted lines are detector line widths in the same unit when the
highest energy of interest sits at half of the positive full scale. Script: `scripts_archive/fig_mca_noise_and_rate.py`
with `soundcard_mca_budget.py`.*

### 12.4 The flat top and the converter's built-in filter

A detector step reaches the software through the converter's decimation filter, a fixed digital filter that rings
before and after the step. The trapezoid's flat top must last until that ringing has died out, or the height depends
on where the step fell between two samples. Table 8 gives the worst height error over the arrival phase for a step
through a filter built to each datasheet's passband, stopband and attenuation and then through a trapezoid with a
20.8 µs rise. Any filter meeting the same specification rings for a similar time, and the models reproduce the
datasheets' group delays within 20 %, except the CS5381 at 96 kHz, which the model makes longer (135 against 94 µs).

*Table 8. Worst flat-top error, relative to the step, over the step's arrival phase, against the flat-top length.
Script: `scripts_archive/decimation_ringing.py`.*

| Converter filter | 10.4 µs | 20.8 µs | 41.7 µs | 78–83 µs | 156–162 µs |
|---|---|---|---|---|---|
| CS5381 at 96 kHz | $2.8\times10^{-1}$ | $1.6\times10^{-2}$ | $8.3\times10^{-3}$ | $4.9\times10^{-3}$ | $1.1\times10^{-3}$ |
| CS5381 at 192 kHz | $8.9\times10^{-3}$ | $3.5\times10^{-3}$ | $4.6\times10^{-4}$ | below $10^{-9}$ | below $10^{-9}$ |
| AK4621 sharp at 192 kHz | $6.7\times10^{-3}$ | $2.2\times10^{-3}$ | $5.6\times10^{-4}$ | $1.4\times10^{-3}$ | $3.1\times10^{-4}$ |
| AK4621 short delay at 192 kHz | $1.2\times10^{-2}$ | $5.9\times10^{-3}$ | $1.6\times10^{-3}$ | $1.9\times10^{-5}$ | below $10^{-9}$ |

On the Scarlett, 192 kHz is the better mode for pulses: its short filter settles completely within about 80 µs,
while the sharper 96 kHz filter still leaves $5\times10^{-3}$ there. A flat top of 40 µs keeps the worst error near
$5\times10^{-4}$, which is 3 eV at 5.9 keV and 0.7 keV at 1332 keV: harmless for scintillators and silicon X-ray
detectors, but for germanium the flat top should reach 80 µs, or the software should correct the error from the
estimated arrival phase, since the filter is the same for every pulse. An analog low-pass in the prefilter does not
help: it slows the step, and the flat top must then cover that rise as well.

### 12.5 Count rate

The software reads one sample of the trapezoid per pulse, at the flat top's centre. Another step changes that sample
only if it arrives within $\tau_r$ before the pulse or within $\tau_r + \tau_f$ after it, a window of
$T_\mathrm{span} = 2\tau_r + \tau_f$; for pulses arriving at random at a rate $n$, a pulse is clean with the probability
$e^{-n T_\mathrm{span}}$, and the accepted rate $n\,e^{-nT_\mathrm{span}}$ peaks at

$$
n_\mathrm{acc,max} = \frac{1}{e\,T_\mathrm{span}} \tag{11}
$$

at an input rate of $1/T_\mathrm{span}$. With $\tau_r = 20$ µs and $\tau_f = 40$ µs, $T_\mathrm{span} = 80$ µs and
$n_\mathrm{acc,max} = 1/(2.718 \times 80\ \mathrm{\mu s}) = 4.6\times10^{3}$ counts/s; 92 % of the pulses are clean at
1000 counts/s. With $\tau_r = 10$ µs and $\tau_f = 20$ µs the maximum is $9.2\times10^{3}$ counts/s. Figure 7 compares
these with Amptek's PX5 processor, which rejects pulses closer than 1.05 peaking times [IF10]: at a peaking time of
25.6 µs, its accepted rate $n\,e^{-2.1\,n\,T_P}$ peaks at $6.8\times10^{3}$ counts/s, between the two sound-card
shapings, while at 0.8 µs it reaches $2.2\times10^{5}$. The sound card thus matches a commercial processor run at the
long peaking times that Si-PIN and CdTe detectors use, and gives up the high rates that an SDD can deliver.

![Figure 7](figures/mca_throughput.png)

*Figure 7. Accepted against input count rate (Eq. 11) for three sound-card shapings and for Amptek's PX5 at peaking
times of 25.6 and 0.8 µs, whose pile-up rejection spans 1.05 peaking times on each side [IF10]. Script:
`scripts_archive/fig_mca_noise_and_rate.py`.*

### 12.6 Gamma spectroscopy

For scintillators the sound card's long shaping costs nothing. Their decay times, 16 ns for LaBr₃:Ce, 230–250 ns for
NaI(Tl), 300 ns for BGO and about 1 µs for CsI(Tl), are far shorter than a 10–20 µs trapezoid [DT2; DT3; DT5; DT16]; Luxium states
that the small pulse-height difference between 1 µs and 12 µs shaping does not affect the energy resolution of NaI(Tl)
near room temperature [DT2, p. 1]. Only CsI(Tl)'s slow component, 3.4–4.1 µs with about a quarter of the light [DT3,
pp. 3–5], needs a rise of 20 µs or more to be collected completely. The lines themselves are wide: 7 % at 662 keV for
NaI(Tl), 2.6–2.9 % for LaBr₃:Ce, 3.8–4.0 % for CeBr₃, about 6 % for CsI(Tl), 9.7 % for BGO and below 2.5 % for a CZT cube
[DT1; DT2; DT3; DT4; DT5; DT6; DT16]. Against them the converter's 60–200 eV with 3 MeV at half scale (Section 12.3) is below 0.03 %, and
the count rates of Section 12.5 suit laboratory and environmental sources.

A scintillator with a photomultiplier needs no charge-sensitive preamplifier. An RC network at the anode integrates
each pulse into a step that decays with its time constant, the analog prefilter of Figure 5 scales it into the line
input's range, and the software pole-zero correction turns the decay back into a step for the trapezoid. With a SiPM the
same chain works, but the SiPM's gain moves by 0.3–1.8 %/°C at fixed bias [DT7], so its bias needs temperature
compensation or the spectrum needs the software stabiliser of Section 12.8.

Germanium is the demanding case. A BEGe detector reaches 1.61–1.67 keV at 1332 keV with its best shaping and 1.71 keV
at a 20 µs shaping time [DT8, Fig. 5], so the long shaping costs 3–6 %. The converter adds 61 eV with the software
low-pass (Section 12.3), which in quadrature with 1.71 keV is $\sqrt{1.71^2 + 0.061^2} = 1.711$ keV. Two conditions
remain: a flat top of about 80 µs, so that the converter filter's ringing does not widen the line (Section 12.4), which
with a 20 µs rise limits the accepted rate to $1/(e \times 120\ \mathrm{\mu s}) = 3.1\times10^{3}$ counts/s; and a gain
held to about 280 ppm over a run (Section 12.8).

### 12.7 X-ray fluorescence

Si-PIN detectors fit the sound card best, because they give their best resolution at exactly the long shaping a sound
card forces. Amptek's 6 mm² Si-PIN reaches about 149 eV at 5.9 keV at a 25.6 µs peaking time and is guaranteed at
139–159 eV at 32 µs; at 0.8 µs it gives about 255 eV [DT9, p. 1; DT10, p. 4]. Its maximum output at 25.6 µs, about
6×10³ counts/s, is what the sound card's 10–20 µs trapezoids also deliver (Figure 7).

A cooled SDD keeps its resolution at long shaping: about 129 eV from 12 to 19 µs for Amptek's 25 mm² SDD, against 134 eV
at 9.6 µs and 230 eV at 0.2 µs [DT11, Figs. 2–4], and Amptek's FAST SDD stays near 131 eV beyond 5 µs [DT10]. What the sound
card gives up is the SDD's rate: at 9.6 µs Amptek's own output is 18×10³ counts/s at 50 % dead time [DT12, p. 3], while
the same SDD at 1 µs handles well over 10⁵. An uncooled SDD is different: its leakage current makes the resolution worse
beyond 1–5 µs, 136 eV at its 1.4 µs optimum at +20 °C but about 160 eV at 20 µs in the pulser line [DT13, Table II and
Fig. 10], so it should be cooled for this use.

CdTe detectors are specified at a 2.4 µs peaking time, below 1.5 keV at 122 keV, and their electronic noise is flat from
4 to 8 µs [DT14, pp. 6 and 10]; no data exist beyond 8 µs. Amptek measures its CdTe resolution with rise-time
discrimination, which rejects the slow pulses of holes trapped in the crystal by their rise time [DT15, p. 1]. A sound
card cannot do this: the rises it would have to compare last up to 300 ns [DT14, p. 6], against a converter bandwidth of
about 46 kHz, so a CdTe spectrum taken through a sound card keeps its low-energy tails.

All three detector families use reset preamplifiers, whose output climbs as a staircase of steps, 0.8 to 3.6 mV per
keV, until a reset returns it [DT9, p. 2; DT11, p. 2; DT12, p. 2; DT14, p. 6]. The analog prefilter must remove the staircase's level with a high-pass, so that
the steps alone set the range, and clamp the reset transient; the software then recognises a reset by its size and sign
and blanks the trapezoid around it. With 40 keV at half of the positive full scale, the converter's 0.8–2.6 eV
(Section 12.3) adds less than 0.03 % to a 125 eV line.

### 12.8 Gain stability

An MCA's energy scale is the gain of the whole chain, so a gain that changes during a run moves every line and, spread
over the run, widens it. If the gain changes steadily by a total fraction $d$, a line at energy $E$ is smeared evenly
over $dE$, which adds the variance $(dE)^2/12$ to the line's $\sigma^2$. The line widens by at most a fraction $w$ while
$d \le (\sigma/E)\sqrt{12\,[(1+w)^2 - 1]}$, and with $w = 1$ % and $\sigma = \mathrm{FWHM}/2.355$,

$$
d_\mathrm{max} = \frac{\sqrt{12 \times 0.0201}}{2.355}\cdot\frac{\mathrm{FWHM}}{E} = 0.208\,\frac{\mathrm{FWHM}}{E} . \tag{12}
$$

For germanium at 1332 keV with 1.8 keV, $d_\mathrm{max} = 0.208 \times 1.8/1332 = 282$ ppm; for an SDD at 5.9 keV with
125 eV, 4400 ppm; for CdTe at 122 keV with 1.2 keV, 2050 ppm; for a Si-PIN with 160 eV, 5700 ppm; for NaI(Tl) with 7 %,
14 600 ppm (`scripts_archive/soundcard_mca_budget.py`, which checks Eq. 12 against a numerical convolution).

**What the converters bring.** The Scarlett's CS5381 drifts by ±100 ppm/°C typical, and its full scale is 1.13 times the
analog supply voltage $V_A$ [IF3, p. 6]; the related CS5361 guarantees ±100 ppm/°C as its limits [GS1, p. 5]. A full
scale that follows the supply makes the interface's analog regulator part of the gain: $\delta G/G = -\delta V_A/V_A$,
so 1 mV on a 5 V supply moves the gain by 200 ppm. The AK4621 drifts by 20 ppm/°C typical, but only with its reference
pin held at 5 V by an external source [IF4, p. 7, note 12]; in its recommended circuit that pin is tied to the analog
supply, so the supply's drift adds on top. A converter with an internal bandgap reference, such as the PCM1840 at
−4.4 ppm/°C from 15 to 35 °C [GS2, p. 5], shows what the class can reach. The gain chips of digitally controlled
preamplifiers specify their gain error, ±0.2 dB typical for the THAT 626x family, but no temperature coefficient [GS3,
p. 2]. Neither Focusrite nor Topping states the gain stability of an interface.

**What whole interfaces measured.** Beguš, Policardi and Drnovšek measured the input sensitivity of two USB sound cards
against an Agilent 3458A multimeter, with a 1 kHz, 1 V rms test signal at 48 kHz that the card itself generated and the
multimeter measured at the same time, so that the ratio of the two readings holds only the input's drift [GS7,
pp. 269–270]. The E-MU 0404, with an AKM AK5385A converter and a potentiometer for its gain, stayed within 300 ppm over
24 hours in a laboratory held at 22.2–22.6 °C, and within 50 ppm over 30 minutes; in a climate chamber cycled from 22 to
32 °C and back, its sensitivity changed by about +300 ppm/°C, with hysteresis between rising and falling temperature
[GS7, Figs. 5–6, p. 271; conclusions, p. 272]. Merely touching its gain knob moved the sensitivity by up to 60 ppm, and turning it to
maximum and back by up to 170 ppm [GS7, Figs. 7–8, p. 271]. The ESI UGM96, with a Cirrus CS5341 converter, moved by up
to 2000 ppm over 12 hours at 22.1–22.3 °C and by about −300 ppm/°C in the chamber [GS7, p. 271 and the second Fig. 8
and Fig. 9 on p. 272; the paper numbers two figures 8]. Both
interfaces thus drift about three times as much as the ±100 ppm/°C of the converter class, and the authors expect that
bypassing the gain potentiometer would improve the long-term stability [GS7, p. 272]: the analog input stage, not the
converter, sets the interface's drift. The same group, using a high-end interface for Johnson-noise thermometry, measures
its reference in place with the same multimeter instead of relying on it [GS11]. An audio analyser built on audio converters, the
QuantAsylum QA403, specifies its relative accuracy as ±0.5 % over 10–35 °C [GS10, p. 2], an envelope of about
200 ppm/°C.

**The benchmarks.** Commercial pulse processors specify 20–75 ppm/°C: Amptek's DP5 below 20 and PX5 below 30 ppm/°C
[IF11; IF10], Ortec's DSPEC 50/502 below 50 ppm/°C [GS6, p. 6], Mirion's Osprey below 75 ppm/°C after 15 minutes [GS5,
p. 3]. The best measured account of MCA electronics, GBS Elektronik's note on its MCA166, finds a warm-up time constant of
33 minutes, a switch-on drift equal to a 4–7 °C change, at least 3 hours to equilibrium, drift that changes with the gain
setting, and the adjustable gain amplifier as the most temperature-sensitive part [GS4]. An interface powered from USB
warms up in the same way; how much is not measured.

**Against the detectors.** Figure 8 sets these numbers beside the detector chains. A NaI(Tl) detector was measured to
drift by about −0.6 %/°C [DT20, Table 2], NaI(Tl)'s light output alone by −0.3 %/°C [DT18], a bialkali photomultiplier's
gain by about −0.4 %/°C [DT17, p. 246], and a SiPM's gain at fixed bias by 0.3–1.8 %/°C [DT7]; for scintillators the
interface's drift is 30 to 100 times smaller than the detector's own, and the stabilisation that the detector needs
anyway covers it. Silicon X-ray chains are close to the converters: Amptek's preamplifiers stay below 20 ppm/°C [DT9,
p. 2], and silicon's pair-creation energy moves the line by about +100 ppm/K, measured at 130–200 K [DT19, Fig. 6]. Their
budgets of 2050–5700 ppm allow 7–19 °C at the ±300 ppm/°C measured on whole interfaces, 20–57 °C at a converter's
100 ppm/°C, or 10–28 mV of supply drift, which a laboratory holds. Germanium's 282 ppm is used up by 0.9 °C at
300 ppm/°C, by 2.8 °C at 100 ppm/°C or by 1.4 mV of supply drift, and the 300 ppm that the better measured interface
drifted over 24 hours at constant room temperature already exceeds it, so germanium spectra need stabilisation.

![Figure 8](figures/gain_drift.png)

*Figure 8. Gain temperature coefficients, as magnitudes in ppm/°C: converter chips from their datasheets [IF3; IF4; GS1;
GS2], two whole USB interfaces as measured against an Agilent 3458A, both with hysteresis [GS7], commercial pulse
processors from their specifications [IF10; IF11; GS4; GS5; GS6], and the parts of
semiconductor [DT9; DT19] and scintillator detector chains [DT7; DT17; DT18; DT20]. The SiPM bar spans 3000–18 000
ppm/°C. A dotted line marks the total gain change that widens a line by 1 % (Eq. 12); a coefficient at that line uses
the whole budget for a 1 °C change. A converter whose full scale follows its supply adds 200 ppm per mV of a 5 V supply,
which is not shown. Script: `scripts_archive/fig_gain_drift.py`.*

**Taking the variable gain out of the path.** The measurements point at the gain stage, so the first remedy is in
hardware: no potentiometer or switched gain between the prefilter and the converter, with all the gain the detector
needs on the user's own prefilter board, built from resistors that track each other and C0G capacitors. There are three
ways to get there.

- *A fixed line input, without modification.* The Scarlett 4i4's inputs 3–4 and the 16i16's back-panel inputs 3–6 are
  fixed-level line inputs with no gain control: +22 dBu maximum, 60 kΩ and 48 kΩ, flat within ±0.02 dB to 20 kHz, and
  −105 and −106 dB THD+N against −100 dB for the variable inputs [IF12, p. 47; IF13, p. 52]; the 18i16 has such inputs
  as 5–8. The 2i2 has none.
- *A stepped gain held fixed.* The 2i2's inputs have no wiper, but their digitally stepped gain is still a switched
  amplifier, the part that GBS found the most temperature-sensitive in its MCA, with a drift that changed with the
  setting [GS4]. The gain must stay at the one setting used for calibration, which only a measurement at that setting
  characterises.
- *A potentiometer replaced by fixed resistors.* On interfaces with an analog gain knob, such as the Topping E2x2 or the
  E-MU 0404, the potentiometer can be bridged or replaced by fixed resistors, as the ERK authors propose [GS7, p. 272].
  This means opening the unit and tracing the input circuit, since the knob's place in it, as a divider or in an
  amplifier's feedback, is not documented. In a stage whose gain is set by a ratio of two resistors, only their
  difference in temperature coefficient counts, $\delta G/G = (\alpha_1 - \alpha_2)\,\delta T$, so two resistors that
  track within 25 ppm/K add at most 25 ppm/K whatever their absolute coefficient.

What remains is the converter, its reference or supply, and the fixed resistors of the input stage. The ERK data do not
split the measured ±300 ppm/°C between the potentiometer and these parts, so how far the coefficient falls toward the
converter's ±100 ppm/°C is a question for test 5 of Section 12.10, run before and after the change.

**A reference on the second channel.** The two inputs of a two-channel converter such as the CS5381 share its reference
and its analog supply, so a stable reference signal on the second input shows the drift that the pair has in common, and
the software can divide it out of the detector channel continuously. The reference must be an AC signal, since the inputs
are AC-coupled, and must come from its own stable source, for example a precision voltage reference switched into a
square wave, not from the interface's own output. For a sine $x[n] = A\cos(\omega n) + w[n]$ of known frequency over a
whole number of periods, with white noise $w[n]$ of rms $\sigma_n$, the least-squares amplitude is
$\hat A = (2/N)\sum_n x[n]\cos(\omega n)$, whose variance is $(4/N^2)\,\sigma_n^2\sum_n\cos^2(\omega n) = 2\sigma_n^2/N$,
so

$$
\frac{\sigma_A}{A} = \sqrt{\frac{2}{N}}\,\frac{\sigma_n}{A} . \tag{13}
$$

Only the noise near the reference's frequency enters, so a reference at 1 kHz sees the Scarlett's white level of
Eq. (8), $\sigma_n = s_w\sqrt{f_s/2} = 1.51\times10^{-8} \times \sqrt{96\,000\ \mathrm{Hz}}\,V_\mathrm{pk} = 4.7\times10^{-6}\,V_\mathrm{pk}$
per sample at 192 kHz, and not the shaped noise above 48 kHz. A reference near full scale fitted over one second
($N = 1.92\times10^{5}$) then gives $\sigma_A/A = \sqrt{2/1.92\times10^{5}} \times 4.7\times10^{-6} = 1.5\times10^{-8}$,
far below any drift here: the tracking is limited by the reference source and by how well the two channels follow each
other, and the drift of each channel's own input resistors is not removed. A source line in the spectrum (below) remains
the only reference that follows the detector as well.

**Stabilisation in software.** The software stabiliser tracks the centroid of a reference line and rescales the gain;
two lines fix gain and zero together [GS9]. A centroid found from $N$ counts of a line of width $\sigma$ scatters by
$\sigma/\sqrt N$, so tracking the gain to a fraction $\varepsilon$ needs

$$
N = \left(\frac{\sigma}{\varepsilon\,E}\right)^2 \tag{14}
$$

counts per correction. For germanium at 1332 keV, $\sigma/E = 1.8/(2.355 \times 1332) = 5.7\times10^{-4}$, and tracking to
50 ppm needs $N = (5.7\times10^{-4}/5\times10^{-5})^2 = 130$ counts; for an SDD at 5.9 keV, $\sigma/E = 9.0\times10^{-3}$,
and tracking to 500 ppm needs 320 counts. The reference decides what is tracked. A gamma line, or an X-ray line of the
sample, follows the whole chain. A pulser injected at the prefilter's input follows only the electronics, which separates
the interface's drift from the detector's. A pulser made by the same interface's output converter is no independent
reference when that converter's full scale follows the same supply as the input converter's: the pulser line then stays
put while the gain moves. Long runs on sound-card spectrometers do drift: one user's LaBr₃ spectrum moved by −1.6 % over a
week at ±1 °C room temperature, a drift the vendor ascribed to the detector side [GS8].

### 12.9 Linearity

A delta-sigma converter is monotonic and has no missing codes. With 24-bit samples, the positive half of the range holds
$2^{23}$ codes, 1024 per channel of an 8192-channel spectrum, and the trapezoid's height averages many samples, so the
converter leaves no comb of uneven channel widths; a comb can come only from software that rebins integer heights. A
16-bit codec, as in the USB dongles of Section 7, leaves only $2^{15}/2^{13} = 4$ codes per channel, where rebinning shows.

Integral nonlinearity can be bounded from the distortion that the interfaces' tests report. For a converter that maps $x$
to $y = x + a_2x^2 + a_3x^3$, a sine of amplitude $A$ gives the relative second and third harmonics
$HD_2 = a_2A/2$ and $HD_3 = a_3A^2/4$. For pulses from 0 to $X \approx A$, the largest departure from the straight line
through the end points is $a_2X^2/4$ for the quadratic term, at $X/2$, and $\tfrac{2}{3\sqrt3}a_3X^3$ for the cubic term,
at $X/\sqrt3$, so relative to $X$

$$
\mathrm{INL}_2 = \frac{HD_2}{2} , \qquad \mathrm{INL}_3 = \frac{8}{3\sqrt3}\,HD_3 = 1.54\,HD_3 . \tag{15}
$$

The CS5381's −110 dB THD+N, $3.2\times10^{-6}$, bounds its own nonlinearity to $1.54 \times 3.2\times10^{-6} = 4.9\times10^{-6}$
of the range [IF3, p. 6]. The whole Scarlett, measured with its third harmonic near −93 dBFS ($2.2\times10^{-5}$) at the
gain of that review [IF5], gives $\mathrm{INL}_3 = 1.54 \times 2.2\times10^{-5} = 3.4\times10^{-5}$, 0.003 % of the range,
below the ±0.025 % that Mirion specifies for its Osprey [GS5, p. 3]; with 3 MeV at half scale that is 0.2 keV, which a
quadratic or cubic energy calibration removes. The bound assumes that the distortion of a 1 kHz sine reflects the static
transfer curve that pulses see, which a pulser test should confirm (Section 12.10).

### 12.10 Tests that the literature does not replace

Several numbers above are bounds or models, and a few have no published measurement at all. Before an interface is
trusted, these tests settle them:

1. **Gapless capture.** A capture of several hours that counts samples and checks the device positions and discontinuity
   flags (WASAPI) or the sample positions (ASIO) shows whether the driver drops data. Topping's Windows driver offers
   ASIO only.
2. **Clean settings.** Clip Safe and Air off, the gain fixed, Topping's digital gain at 0 dB, 24-bit samples; a sine of
   known amplitude, checked with a voltmeter, confirms that nothing rescales the samples.
3. **The step response.** A fast step from a pulse generator, recorded at 96 and 192 kHz, shows the converter filter's
   ringing and the low-frequency corner, and fixes the flat top of Section 12.4.
4. **The noise at the chosen shaping.** A recording with the input terminated, shaped by the program itself, gives the
   converter's share directly, to compare with Eqs. 8–10.
5. **Gain against temperature and time.** A pulser with its own stable reference, not the interface's output, feeds the
   input that will carry the detector, at the one gain setting that will be used; the program logs the pulser line's
   centroid together with the interface's case temperature and the USB supply voltage from a cold start for at least
   3 hours, and then while the room temperature changes by a few degrees. This gives the warm-up curve and the
   temperature coefficient that no maker publishes. Run on both inputs of a pair at once, it also shows how well the two
   channels track, which decides what a reference on the second channel can remove (Section 12.8), and run before and
   after a potentiometer is bypassed, it shows what the bypass gains.
6. **Linearity.** Stepping the pulser's amplitude over the range and fitting the line centroids gives the integral
   nonlinearity that Eq. (15) only bounds.

## 13. Choosing a software stack for the home-built program

The new program has to do several jobs at once. It must capture two or more channels without losing or altering a
sample. It must compute spectra (FFT and Welch averages), run filters and the MCA's pulse shaping, and demodulate for
lock-in and frequency-response (FRA) measurements. And it must show the results, on Windows first and preferably also on
Linux, perhaps operated from another computer on the local network (LAN). The software stack (the languages, libraries
and user-interface toolkit) decides which of these jobs come easily and which fight the tools. Two further
requirements narrow the choice: the program must have zero dead time, so that no stretch of the input goes unanalysed,
and its window must stay responsive whatever the analysis is doing; latency matters as well. The program is for
personal use first and may later be released under a permissive open-source licence. This section first settles the
requirement that can rule a stack out on its own, the capture path (Section 13.1). It then measures whether the
analysis needs a compiled language (13.2), checks what a browser can and cannot do (13.3) and compares five stacks
(13.4). Section 13.5 measures what dead time and latency demand of the process layout, Section 13.6 compares four
layouts built around a native engine, Section 13.7 gives a suggested combination, Section 13.8 shows how a web
interface is added beside the desktop window, Section 13.9 compares one web interface with the desktop window,
Section 13.10 checks that a web interface can show spectrograms and colour-graded displays, Section 13.11 places
WebAssembly, Section 13.12 compares languages for the native engine, and Section 13.13 shows how the phase of every
sample is kept through the ring buffer for lock-in and other phase-sensitive measurements. The choice itself is left
open.

### 13.1 The capture path decides first

Sections 1, 10 and 12.10 fix what the capture layer must do. On Windows it must open WASAPI in exclusive mode, or ASIO,
so that the converter's codes arrive unchanged; on Linux it must open an ALSA `hw:` device, which converts nothing
[AL1]. With every block of samples it must keep the information that reveals a gap: the device position and
discontinuity flag of each WASAPI packet [M7; M8], the sample position of each ASIO buffer [S5], or the `-EPIPE` return
with which ALSA reports an overrun [AL2]. And it must never let the device's own buffer overflow.

The last requirement sets the threading. In WASAPI's event-driven exclusive mode the endpoint buffer is exactly one
device period long, because `IAudioClient::Initialize` requires the buffer duration to equal the period in that mode
[M12]. The program therefore has to empty the buffer once per device period, and a thread that also analyses data or
draws a window will sometimes be late. The capture belongs in a thread of its own that does nothing but copy each
packet, with its position and flags, into a ring buffer, a circular store large enough to ride out any pause of the rest
of the program. The data rate that this thread handles is

$$
R = N_\mathrm{ch}\,f_s\,b, \tag{16}
$$

with $N_\mathrm{ch}$ the number of channels, $f_s$ the sample rate and $b$ the bytes per sample. For two channels at
192 kHz in 24-bit samples carried in 32-bit words ($b = 4$ B),
$R = 2 \times 192\,000\ \mathrm{s^{-1}} \times 4\ \mathrm{B} = 1.536$ MB/s, or 12.3 Mbit/s. A ring buffer that rides out
a pause of duration $T_p$ needs the memory

$$
M = R\,T_p. \tag{17}
$$

For $T_p = 10$ s, $M = 1.536\ \mathrm{MB/s} \times 10\ \mathrm{s} = 15.4$ MB, and a full minute needs 92 MB, so the buffer
can be generous enough that no realistic pause of the analysis or the window loses data.

How late the capture thread itself may be depends on the driver mode. In the event-driven exclusive mode the device
buffer is one device period long [M12], and the default buffer of Windows' audio stack is 10 ms [M10]. Outside the
event-driven mode the buffer length is not tied to the period, and Microsoft gives limits of 2 s and 5 s for an
exclusive-mode buffer in what it calls push and pull mode [M12]. A capture thread that polls a long buffer every few
milliseconds therefore keeps a short latency and gains a deadline of up to seconds, provided the driver grants the long
buffer, which only a test of the module will show. Microsoft's own exclusive-mode example also asks the Multimedia
Class Scheduler Service (MMCSS) to raise the thread's priority, with `AvSetMmThreadCharacteristics` and the task name
"Pro Audio" [M1]. On Linux the size of the device's ring buffer is one of the hardware parameters that the program
sets when it opens the device [AL2].

The requirement plays out differently in each language. A C++ program contains the capture thread directly. In C#,
NAudio already hands every packet's flags and positions to the program (Section 10) and has an ALSA package for Linux
[L6]. In Python two facts get in the way. First, python-sounddevice can open WASAPI in exclusive mode
(`WasapiSettings(exclusive=True)`) [L2], but it sits on PortAudio, whose WASAPI code never reads the discontinuity flag
(Section 10). Second, an audio callback written in Python runs inside the interpreter, with its global lock and garbage
collector; python-rtmixer exists for this reason, and moves the callback into C so that it "doesn't invoke the Python
interpreter" [SW12]. A Python program that must detect gaps therefore needs a small native capture module, written in C
or C++ around `IAudioCaptureClient` on Windows and `snd_pcm_readi` on Linux, and bound to Python with nanobind or
pybind11 (both BSD-3-Clause) [SW17]. WASAPI reaches a USB interface through the maker's driver when one is installed,
which takes precedence, and otherwise through the USB Audio 2.0 class driver, `usbaudio2.sys`, that Windows ships since
Windows 10 version 1703 [M17], so the first capture tests need no maker's driver and no ASIO. ASIO can be added to the
same module later, under the licence terms of Section 10; an interface whose maker supplies only an ASIO driver, such as
the Topping (Section 12.10), needs it unless Windows' class driver serves the device. A browser cannot load such a
module at all (Section 13.3).

### 13.2 The analysis needs a few percent of one core

The usual reason to write a measurement program in C++ is speed, so it is worth measuring whether NumPy and SciPy keep up
at the data rate of Eq. (16) with room to spare. The script `scripts_archive/python_dsp_benchmark.py` runs the
analyser's operations on synthetic noise at 192 kHz and reports, for each, the load

$$
L = \frac{t_\mathrm{proc}}{T_\mathrm{data}}, \tag{18}
$$

the processing time $t_\mathrm{proc}$ divided by the duration $T_\mathrm{data}$ of the data processed, as a share of one
processor core; each test takes the fastest of seven repetitions. The streaming tests process one second in 100 blocks
of 10 ms and carry the filter state from block to block, as a live program would. The machine was a Windows PC with an
Intel Tiger Lake processor (family 6, model 140), Python 3.13.9, NumPy 2.3.5, SciPy 1.18.1 and numba 0.62.1, and
it was in other use, so the script was run three times. Table 9 and Figure 9 give the range over the three runs.

*Table 9. Load of the analyser's operations in Python at 192 kHz, as a share of one core, range over three runs
(Eq. 18; `research_records/python_dsp_benchmark_output.txt`).*

| Operation | Data per test | Load (% of one core) |
|---|---|---|
| FFT of $2^{20}$ points, NumPy, 64-bit floats | 1 channel, 5.46 s | 0.37–0.45 |
| FFT of $2^{20}$ points, `scipy.fft`, 32-bit floats | 1 channel, 5.46 s | 0.20–0.26 |
| Welch spectrum, 16 384-point segments, 50 % overlap | 2 channels, 1 s | 1.8–2.8 |
| Lock-in: complex mixing, 4th-order Butterworth low-pass in second-order sections, decimation to 1 kHz, 10 ms blocks | 2 channels, 1 s | 1.4–5.1 |
| One frequency-response point (single-frequency DFT) | 2 channels, 1 s | 0.22–0.53 |
| Pole-zero-corrected trapezoid, NumPy, vectorised | 1 channel, 1 s | 0.27–0.43 |
| The same trapezoid, `scipy.signal.lfilter`, 10 ms blocks | 1 channel, 1 s | 0.26–0.71 |
| The same trapezoid, per-sample loop compiled with numba | 1 channel, 1 s | 0.05–0.14 |
| Trigger: threshold crossings and the maximum of each pulse | 1 channel, 1 s | 0.03–0.07 |

The three trapezoid forms compute the same filter: the streamed IIR form and the vectorised form agree to
$1.5 \times 10^{-12}$, the numba loop and the vectorised form agree exactly, and an exponential pulse whose decay matches
the pole-zero constant $M$ gives the expected flat top $k\,(M + 1) = 4 \times 10.6 = 42.4$ for a rise of $k = 4$ samples
(20 µs at 192 kHz) and $M = 9.6$ samples.

![Figure 9](figures/python_dsp_load.png)

*Figure 9. The load of each operation of Table 9 in Python at 192 kHz, on a logarithmic axis: the bar spans three runs,
the dot marks the median, and the dashed line marks one core fully busy, the limit for keeping up in real time.
Drawing: `scripts_archive/fig_python_dsp_load.py`.*

An analyser that runs everything at once on two channels (FFT, Welch spectrum, lock-in, a frequency-response point,
and the trapezoid and trigger on each channel) adds up to

$$
L_\mathrm{tot} = 2L_\mathrm{FFT} + L_\mathrm{Welch} + L_\mathrm{lock\text{-}in} + L_\mathrm{DFT} + 2L_\mathrm{trap} +
2L_\mathrm{trig}. \tag{19}
$$

With the largest values of the three runs and the streamed trapezoid,
$L_\mathrm{tot} = (2 \times 0.45 + 2.82 + 5.13 + 0.53 + 2 \times 0.71 + 2 \times 0.07)\ \% = 10.9$ %; with the smallest,
$L_\mathrm{tot} = (2 \times 0.37 + 1.81 + 1.44 + 0.22 + 2 \times 0.26 + 2 \times 0.03)\ \% = 4.8$ %. Even the slow run
leaves about 90 % of one core free, and a current PC has several. A compiled program would make each operation faster,
but it would be removing a load that is already small, at the price of compiling every change to the analysis. For the
loops that do not vectorise, such as a pile-up inspector that steps through pulses one by one, numba gives compiled
speed inside Python: its per-sample trapezoid ran 3 to 5 times faster than the vectorised NumPy form. Two things are not
measured here: drawing, which Section 13.5 measures, and running the operations concurrently, since Eq. (19) adds
separately timed tests. Python 3.14's free-threaded build, without the global interpreter lock, is now officially
supported but optional [SW13]; at this load it is not needed.

### 13.3 A browser can show results but cannot capture them

A browser is attractive because the same page works on every computer and across the network, so it is worth checking
both uses separately: the browser as the whole program, and the browser as the window of a program that runs elsewhere.

As the whole program, it fails on the capture path of Section 13.1, for five reasons:

1. **Shared mode only.** Chromium's Windows capture code opens the device with `IAudioClient::Initialize` in
   `AUDCLNT_SHAREMODE_SHARED`, has no exclusive-mode path, and expects at most two channels [SW6]. The samples
   therefore pass the Windows audio engine of Section 1, with its format conversion and effects.
2. **Voice processing.** The capture constraints `echoCancellation`, `autoGainControl` and `noiseSuppression` exist
   for speech [SW4]; a measuring page must switch all three off and confirm the settings it was given.
3. **Resampling and fixed blocks.** The Web Audio API resamples a captured track to the audio context's rate whenever
   the two differ [SW3, `MediaStreamAudioSourceNode`], and it processes audio in render quanta of 128 frames unless
   the page asks for another size [SW3, `AudioContextOptions`].
4. **No gap positions.** Chromium itself detects jumps of the device position and counts them as glitches [SW6], but a
   page sees at most the counters that the Media Capture Extensions draft proposes: the number and duration of
   delivered and dropped audio frames, which the draft marks as lacking Working Group consensus [SW5]. A count of
   dropped frames says that samples were lost, not where in the record, so Eq. (2) cannot be applied gap by gap.
5. **No way around the browser's capture.** No web interface reaches ASIO or exclusive mode, and WebUSB refuses to claim
   interfaces of the protected classes, which include Audio (class 0x01) [SW1]. Chrome lifts that rule only for
   Isolated Web Apps with the `usb-unrestricted` permission [SW2], and such an app would then have to implement USB
   audio streaming itself.

A page that tolerates resampling, such as a classroom spectrum display, is possible; a pulse-height analyser or a
bit-exact distortion measurement is not.

As the window of a program that runs on the PC, the browser works well, and it is the natural route to operation over the
LAN. The traffic is small because only results travel. Two spectrum traces of $N_\mathrm{pts}$ points in $b$-byte floats,
updated $f_u$ times per second, need

$$
R_\mathrm{disp} = N_\mathrm{tr}\,N_\mathrm{pts}\,b\,f_u \tag{20}
$$

with $N_\mathrm{tr}$ the number of traces. For $N_\mathrm{tr} = 2$, $N_\mathrm{pts} = 4096$, $b = 4$ B and $f_u = 20$ Hz,
$R_\mathrm{disp} = 2 \times 4096 \times 4\ \mathrm{B} \times 20\ \mathrm{s^{-1}} = 655$ kB/s, or 5.2 Mbit/s; an MCA
histogram of 8192 channels at 2 updates per second needs $8192 \times 4\ \mathrm{B} \times 2\ \mathrm{s^{-1}} = 66$ kB/s.
Both fit a wired LAN easily. The costs lie elsewhere: a second language (JavaScript or TypeScript) for the interface, plot
code in the browser (uPlot, for example, MIT [SW17]), web controls in place of the Windows ones, and a network server
that must be protected. REW (Section 6) and the QA40x application (Table 4) both serve their APIs on localhost only,
which is the safe default; opening such a server to the LAN calls for at least an access token.

### 13.4 Five stacks compared

Table 10 sets five stacks side by side, and Figures 10 to 14 draw each as the path of the samples from the interface to
the user, coloured by the language or layer of each stage.

*Table 10. Five software stacks for the program. Licences as read on 7 December 2026 [SW7–SW17; L6].*

| Stack | Capture with gap information | Analysis | Window | Linux | Remote use | Licences of the parts | Verdict |
|---|---|---|---|---|---|---|---|
| Python with a native capture module (Figure 10) | Own module: WASAPI exclusive, ALSA `hw:`, ASIO optional | NumPy, SciPy; numba for loops | PySide6 (Qt Widgets) in the Windows style; PyQtGraph | Same code | Optional local API for a browser or scripts | NumPy and SciPy BSD-3-Clause, numba BSD-2-Clause, PyQtGraph MIT, PySide6 LGPLv3 or commercial, nanobind BSD-3-Clause | Limited in one process; split into processes in Section 13.6 |
| C++ with Qt (Figure 11) | Part of the program | An FFT library (pocketfft BSD-3-Clause, or FFTW GPL-2.0-or-later or commercial) and own filters | Qt Widgets in the Windows style; a plot widget such as QCustomPlot (GPL or commercial) | Same code, rebuilt | Has to be written | Qt LGPLv3, GPLv3 or commercial | Limited |
| C# on .NET (Figure 12) | NAudio: flags and positions per packet; own ASIO binding | Math.NET Numerics, FftSharp (both MIT) and own filters | Windows Forms, the native Windows controls; ScottPlot (MIT) | Audio through NAudio's ALSA package; the window must move to another toolkit, such as Avalonia (MIT), which draws its own controls | Has to be written | NAudio and the rest MIT | Limited |
| Engine with a web interface (Figure 13) | As in the first row | As in the first row | Web page with web controls | Same code | Built in | As in the first row, plus a web server (FastAPI, MIT) and a browser plot library (uPlot, MIT) | Limited |
| Everything in a browser (Figure 14) | Shared-mode, resampled, at most two channels in Chromium, no gap positions | JavaScript or WebAssembly | Web page | Same code | Built in | — | Rejected |

![Figure 10](figures/stack_python_native.png)

*Figure 10. A Python program with a small native capture module, all in one process: the module captures the samples in
its own thread with their device positions and gap flags and fills a ring buffer; the analysis and the desktop window
are Python; a local API, which can stay switched off, serves scripts and a browser elsewhere on the LAN. Section 13.5
explains the verdict. Drawing: `scripts_archive/fig_software_stacks.py`.*

![Figure 11](figures/stack_cpp_qt.png)

*Figure 11. Everything in C++ with Qt Widgets. The capture is the same as in Figure 10; the analysis is compiled, and its
filters, spectral estimators and fits have to be assembled from libraries or written. Drawing:
`scripts_archive/fig_software_stacks.py`.*

![Figure 12](figures/stack_csharp_dotnet.png)

*Figure 12. Everything in C# on .NET. NAudio provides the capture with packet flags and positions and an ALSA package for
Linux; Windows Forms, a Windows-only framework, gives the native controls, so a Linux version needs another toolkit.
Drawing: `scripts_archive/fig_software_stacks.py`.*

![Figure 13](figures/stack_web_interface.png)

*Figure 13. Capture and analysis on the PC as in Figure 10, with the whole interface a web page served over HTTP and
WebSocket, on the same PC or on another one on the LAN. Drawing: `scripts_archive/fig_software_stacks.py`.*

![Figure 14](figures/stack_pure_browser.png)

*Figure 14. Everything inside a browser page. The samples pass three stages that can change them (dashed red frames):
the Windows audio engine in shared mode, the browser's capture with its voice processing, and the Web Audio graph, which
resamples to its own rate. Drawing: `scripts_archive/fig_software_stacks.py`.*

**Python with a native capture module.** Only the capture is native; everything that changes often, the analysis and
the window, is in the language with the widest numerical toolset. The window uses Qt Widgets, which on Windows draws
with the platform styles `windows11` or `windowsvista` [SW8], so the controls follow the Windows look without any
styling, and the same code runs on Linux. With a long ring buffer it has no dead time, but the analysis shares one
process with the window's drawing and garbage collection, whose pauses Section 13.5 measures; Section 13.6 therefore
splits it into processes. The native module has to be written and built for each platform.

**C++ with Qt.** This is the fastest stack and keeps one language from the driver to the window; Open Sound Meter
(Table 4) is built this way, in C++17 with Qt QML and its own WASAPI, ASIO, Core Audio and ALSA back ends. The speed
is not needed at the load of Section 13.2, and every change to the analysis is a compile. Filter design, spectral
estimation and fitting, which SciPy provides in one package, have to be assembled from several libraries or written.
C++ becomes the better choice if the program must later run without Python, for example on an embedded board.

**C# on .NET.** On Windows this is the most direct route: NAudio already passes flags and positions (Section 10), Windows
Forms is the Windows control set, and ScottPlot draws the plots; QuantAsylum's QA40xPlot (Table 4) is a C# program,
built on WPF. Linux is its weak side: Windows Forms is a framework for Windows desktop programs [SW14], and the
cross-platform alternative Avalonia draws all controls with its own rendering engine, with "no native control wrappers"
[SW16].

**Engine with a web interface.** Remote operation comes built in, and the interface looks the same on every computer.
The interface is then written in a second language, and its controls are web controls. This stack suits a headless
computer next to a detector, operated from elsewhere, better than a desktop instrument.

**Everything in a browser.** Rejected for measurement, for the reasons of Section 13.3.

### 13.5 Dead time and latency set the process layout

Zero dead time and a responsive window are requirements on the worst case, not on the average: one late block can lose
samples, and one long pause makes the window stutter. This section therefore states where dead time can arise,
measures the worst-case pauses of Python, of the hand-over between processes and of drawing, and adds up the latency
from the converter to the screen.

**Where dead time can arise.** Dead time here means any stretch of the input that the analysis never sees. It can arise
in four places:

1. **In the driver and the USB link.** A device buffer that the capture thread fails to empty in time, or a dropout
   below it, loses samples. No program layout can promise that this never happens. The program can make it rare, with
   a long driver buffer and MMCSS priority (Section 13.1), and it can detect every gap from the device positions and
   flags and subtract it from the live time (Eq. 2).
2. **Between the capture and the analysis.** The ring buffer overflows if the analysis falls behind for too long. If
   the analysis has the load $L$ of Eq. (18) and stops reading for at most $T_\mathrm{stall,max}$, it never loses data
   provided that

   $$
   L < 1 \quad \text{and} \quad T_\mathrm{stall,max} < T_\mathrm{ring} = \frac{M}{R}, \tag{21}
   $$

   with $T_\mathrm{ring}$ the duration that the ring buffer of Eq. (17) holds. After a stall the analysis works off
   the backlog $R\,T_\mathrm{stall}$ at the net rate $R/L - R$, which takes $T_\mathrm{stall}\,L/(1-L)$; for
   $L = 0.05$ that is $0.053\,T_\mathrm{stall}$.
3. **Inside the analysis.** A program that skips blocks when it is behind, or computes spectra from non-overlapping
   snapshots, ignores samples by design. A stream processor that carries its filter state from block to block
   (Section 13.2) and uses contiguous, overlapping FFT segments uses every sample.
4. **In the pulse processing itself.** Pile-up rejection loses pulses at high count rates (Section 12.5). That loss
   follows from the shaping times, not from the software, and the live time corrects it as in commercial pulse
   processors.

The program therefore adds no dead time if the capture never waits for anything, Eq. (21) holds for every consumer of
the raw stream, and the analysis is a stream processor. Display data are a different class. Histograms, averages and
records accumulate where the analysis runs, and the window only fetches snapshots of them, so a window that skips a
frame loses nothing. The rule that follows is that measurement data are lossless and stay with the analysis, display
data are "latest wins", and the analysis never waits for a client.

**What Python, the hand-over and drawing cost.** The script `scripts_archive/latency_ipc_benchmark.py` measured the
worst cases on the same machine as Table 9, in two runs; Table 11 gives the ranges.

*Table 11. Pauses and hand-over times in Python and between processes, medians and the worst value of each run, range
over two runs (`research_records/latency_ipc_benchmark_output.txt`).*

| Quantity | Median | Worst in the run |
|---|---|---|
| Python stream worker, one 10 ms block of two channels at 192 kHz (lock-in, trapezoid, trigger, Welch accumulation; 2000 blocks) | 0.24–0.26 ms | 2.0–3.8 ms |
| Cyclic garbage collection during that run (two passes per run) | 0.15 ms | 0.30 ms |
| Full garbage collection with about two million container objects alive | 179 ms | 180–184 ms |
| Wake-up of a waiting thread in the same process (`threading.Event`) | 0.009 ms | 0.067–0.080 ms |
| Actual duration of `time.sleep(1 ms)` | 1.65–1.69 ms | 2.1–2.5 ms |
| A 10 ms block written to shared memory, announced through a pipe and copied out by another process, one way | 0.12–0.13 ms | 0.25–0.62 ms |
| Copy of one second of two-channel 32-bit audio (1.5 MB) out of shared memory | 0.27–0.35 ms | 0.34–0.44 ms |
| Round trip of a 64-byte message between processes through a pipe | 0.021–0.022 ms | 0.12–0.23 ms |
| The same through localhost TCP | 0.029–0.030 ms | 0.16–0.23 ms |
| The same through ZeroMQ 4.3.5 REQ/REP over localhost TCP | 0.081–0.082 ms | 17–21 ms |
| PyQtGraph on PySide6, set data and paint 800 × 400 pixels, offscreen software raster: two 4096-point spectra | 5.9–6.1 ms | 8.5–9.4 ms |
| The same: an 8192-channel histogram with filled steps | 17.9–18.0 ms | 27–29 ms |
| The same: an 8192-channel histogram with unfilled steps (second run only) | 5.5 ms | 8.5 ms |
| The same: one second of a 192 kHz trace with peak downsampling | 10.8–11.1 ms | 12.5–13.8 ms |

Five points follow from Table 11:

- **Python processing adds jitter, not dead time.** The Python stream worker took at most 3.8 ms for a 10 ms block. With
  a ring buffer of $T_\mathrm{ring} = 10$ s, Eq. (21) holds with a margin of $10\ \mathrm{s} / 3.8\ \mathrm{ms} \approx
  2600$, and even the 184 ms full collection fits 54 times. Python processing in a process of its own therefore delays
  results by milliseconds now and then but loses no samples.
- **The garbage collector is the pause to watch.** In a process holding two million objects, one full collection
  stopped everything for 180 ms, longer than the 0.1 s within which a response feels instantaneous [SW23]. Python
  3.14.0 to 3.14.4 shipped an incremental collector meant to cut such pauses, but 3.14.5 went back to the generational
  collector of 3.13 [SW19]. A processing process should hold a small heap and call `gc.freeze()` after start-up, which
  moves all existing objects out of later collections [SW18]; a window process with a large heap should not also do the
  processing.
- **Separate processes are cheap.** A 10 ms block moves between processes in about 0.13 ms and at worst 0.6 ms, about
  1 % and 6 % of the block period, and one second of audio copies out of shared memory in 0.3 ms. ZeroMQ is fast in the
  median, but its worst round trip was 17–21 ms in both runs, while shared memory with a pipe or socket for notices
  stayed within 0.6 ms.
- **Drawing needs its own process and sensible rates.** One update of a plot takes 5–18 ms. The filled histogram
  exceeds the 16.7 ms of a 60 Hz frame, so histograms are better drawn unfilled or at a few updates per second; spectra
  can follow every frame. Drawn in a process of its own, a slow plot can never delay the analysis.
- **Timers are fine for polling.** Since Python 3.11, `time.sleep()` on Windows uses a high-resolution waitable timer
  [SW20], so a polling loop holds about 1 ms, and a thread woken by an event runs within 0.08 ms.

**Latency from the converter to the screen.** The latency of a displayed result is the sum

$$
\tau = \tau_\mathrm{conv} + \tau_\mathrm{drv} + \tau_\mathrm{blk} + \tau_\mathrm{meas} + \tau_\mathrm{ipc} +
\tau_\mathrm{draw} + \tau_\mathrm{frame} \tag{22}
$$

of the group delay $\tau_\mathrm{conv}$ of the converter's decimation filter, the driver's buffering
$\tau_\mathrm{drv}$, the processing block $\tau_\mathrm{blk}$, the measurement's own time $\tau_\mathrm{meas}$, the
hand-over between processes $\tau_\mathrm{ipc}$, the drawing $\tau_\mathrm{draw}$ and one display frame
$\tau_\mathrm{frame}$. Table 12 and Figure 15 fill it in for three displays, with $\tau_\mathrm{conv} = 5/f_s = 26$ µs
(CS5381 at 192 kHz, Table 7), $\tau_\mathrm{drv} = 10$ ms (the default buffer of Section 13.1),
$\tau_\mathrm{blk} = 10$ ms, $\tau_\mathrm{ipc} = 0.13$ ms and $\tau_\mathrm{draw}$ from Table 11, and
$\tau_\mathrm{frame} = 1/60$ s $= 16.7$ ms. The measurement's own time is the segment length
$N/f_s = 16\,384/192\,000$ s $= 85.3$ ms for the Welch spectrum; the 1 % settling time of the lock-in's 4th-order
Butterworth low-pass at 100 Hz, 16.6 ms, computed from its step response (its group delay at low frequency, 4.16 ms,
matches the analog prototype's $(1/\omega_c)\sum_{k=1}^{4}\sin\frac{(2k-1)\pi}{8} = 2.613/(2\pi \times 100\ \mathrm{Hz})$);
and the trapezoid's rise and flat top, $20.8 + 40$ µs, for a pulse.

*Table 12. Latency from the converter to the screen for three displays, Eq. (22), in ms (`scripts_archive/latency_budget.py`).
The lock-in's strip chart is taken to cost the drawing time of the two spectra; it was not timed separately.*

| Stage | Welch spectrum, 16 384-point segments | Lock-in, 100 Hz low-pass | Pulse into the MCA histogram |
|---|---|---|---|
| Converter's decimation filter | 0.026 | 0.026 | 0.026 |
| Driver buffer, one device period | 10 | 10 | 10 |
| Processing block | 10 | 10 | 10 |
| The measurement's own time | 85.3 | 16.6 | 0.061 |
| Hand-over between processes | 0.13 | 0.13 | 0.13 |
| Drawing | 6.1 | 6.1 | 5.5 |
| One display frame at 60 Hz | 16.7 | 16.7 | 16.7 |
| Total | 128.2 | 59.5 | 42.4 |

For the Welch spectrum, $\tau = (0.026 + 10 + 10 + 85.3 + 0.13 + 6.1 + 16.7)$ ms $= 128.2$ ms.

![Figure 15](figures/latency_budget.png)

*Figure 15. The stages of Eq. (22) for the three displays of Table 12, on a logarithmic axis, with their totals and the
0.1 s within which a response feels instantaneous. Drawing: `scripts_archive/latency_budget.py`.*

The hand-over between processes is the second-smallest stage; the latency is set by the measurement's own time, the
driver period, the block and the display frame. A spectrum with $f_s/N = 11.7$ Hz resolution cannot appear sooner than
85 ms after its data, whatever the stack. A click in the window reaches the analysis in a 0.03 ms round trip, takes
effect at the next block, within 10 ms, and shows after the display latency. Shorter driver periods and blocks would
cut $\tau_\mathrm{drv} + \tau_\mathrm{blk}$ from 20 ms to a few, but they shorten the capture thread's deadline as well
(Section 13.1). With zero dead time required, a long driver buffer polled every few milliseconds is the better trade.

**Closed loops are a different matter.** If an output must react to the input, as in a feedback loop or an adaptive
stimulus, the loop has to close inside the native audio thread, with input and output on one device. A Python process
cannot sit in that loop, because its worst pauses (Table 11) exceed any useful loop delay. The round trip through a USB
interface is set by its driver's and firmware's buffers; the driver reports its own figure through
`IAudioClient::GetStreamLatency` [M15], and a cable from output to input lets the program measure it in samples.
Open-loop measurements need no such loop: a frequency-response sweep or a lock-in stimulus is aligned with the input
afterwards, through the device positions or a loopback reference on the second input (Table 1).

### 13.6 Four layouts around a native engine

Section 13.5 puts three demands on the layout: the stage that captures must never wait for anything, the stage that
analyses must satisfy Eq. (21), and the window must draw in a process whose pauses touch nothing else. Table 13
compares four layouts that meet the first demand with a native engine, and Figures 16 to 19 draw them with a dashed
frame around each operating-system process.

*Table 13. Four process layouts with a native capture engine; times from Table 11.*

| Layout | Processes | Dead time | Window | Flexibility of the analysis | Latency added by the layout | Remote use | Verdict |
|---|---|---|---|---|---|---|---|
| Native engine with a Python window (Figure 16) | Engine; window; optional Python worker | None from the program: capture and streaming analysis are native and never wait | Own process; may stall, change or restart without effect on the measurement | Streaming algorithms native; a Python worker on the raw stream for experiments; fits and tools in the window | About 0.13 ms per hand-over | Through a Python web gateway (Section 13.8); the same client library for scripts | Suggested |
| Native capture, Python processing, Python window (Figure 17) | Capture; processing; window | None while Eq. (21) holds: worst block 3.8 ms against a ring of seconds | As in the first row | Highest: every algorithm in Python | Jitter of milliseconds from Python, plus the hand-over | Has to be added | Good as a first stage |
| Native engine with a web interface (Figure 18) | Engine; browser | As in the first row | The browser's own process, with web controls | Streaming algorithms native; the interface in JavaScript | WebSocket; on the LAN the network adds its delay | Built in | Limited |
| Native engine inside the window's process (Figure 19) | One | None while the process runs; a crash or restart of the window stops the measurement | Native threads run through the window's pauses, but a long garbage collection still freezes the window | As in the first row, without the separate worker | None | Has to be added | Limited |

![Figure 16](figures/layout_engine_python_window.png)

*Figure 16. The suggested layout: a native engine process captures, keeps the raw ring buffer and the recording, runs
the streaming analysis and serves results through shared memory and a local socket. The window, an optional Python
worker that reads the raw stream, and an optional web gateway for browsers (Section 13.8) are clients that can stop and
restart. Drawing: `scripts_archive/fig_process_layouts.py`.*

![Figure 17](figures/layout_three_processes.png)

*Figure 17. Three processes: a native capture process records and fills a raw ring buffer in shared memory, a Python
process does all the processing and writes results to shared memory, and a Python process draws the window. Drawing:
`scripts_archive/fig_process_layouts.py`.*

![Figure 18](figures/layout_engine_web.png)

*Figure 18. The engine of Figure 16 with its own web server; the whole interface is a browser page, on the same PC or
on another one on the LAN. Drawing: `scripts_archive/fig_process_layouts.py`.*

![Figure 19](figures/layout_engine_in_window.png)

*Figure 19. The engine as a native extension module inside the window's Python process; its threads never enter the
interpreter, but the measurement lives and dies with the window. Drawing: `scripts_archive/fig_process_layouts.py`.*

**Native engine with a Python window.** The engine owns everything that must not stop: the capture, the raw ring buffer
and recording, the streaming analysis whose results accumulate (histograms and live time, lock-in outputs, averaged
spectra), and the store from which clients fetch results. The clients connect through one interface and may come and
go: the PySide6 window, a Python worker that reads the raw stream for experiments, scripts and a browser. The window can
be closed, changed and restarted during an overnight gamma measurement without losing a count. The cost is that each
streaming algorithm ends up in native code, written there from the start or ported from a Python prototype.

**Native capture, Python processing, Python window.** Only the capture is native. Python does all the processing, in a
process of its own with a small heap, so its worst pauses stay in milliseconds (Table 11), and Eq. (21) holds with a
wide margin. This is the fastest way to develop and change algorithms, and since the capture process records the raw
stream, any processing can be rerun on the recording. Its price is jitter of milliseconds in the results and the
discipline of keeping the processing process small.

**Native engine with a web interface.** The engine of Figure 16 carries an HTTP and WebSocket server; permissively
licensed C++ libraries for this exist, such as Boost.Beast (Boost Software License) and IXWebSocket (BSD-3-Clause)
[SW24]. Dead time and latency are those of Figure 16, because the engine is the same; the differences all lie in the
interface, and against the Python window they are disadvantages:

1. **No numerical toolkit at the interface.** In the Python window, peak fits, energy calibration, net areas of regions
   of interest and quick one-off analyses run with NumPy and SciPy on data fetched from shared memory. A browser has no
   comparable library, so these tools are either written in JavaScript, moved into the engine, where every change is
   native code, or served by an extra Python process, which brings back a third component.
2. **Everything shown crosses a protocol.** The page cannot map the engine's shared memory; every displayed array is
   packed and sent through the WebSocket. Zooming into a long raw record needs a new request so that the engine reduces
   the visible stretch to screen resolution, where the Python window reads the raw ring and reduces it locally. The
   engine therefore carries display logic, and engine and page need a versioned message format. The volumes are small
   (Eq. 20), so the cost is complexity, not bandwidth.
3. **A second technology for the interface.** HTML, CSS and JavaScript or TypeScript, usually with a framework and a
   build tool chain. A dense instrument interface, with many numeric fields, tables, docked panels, keyboard shortcuts
   and file dialogs, is assembled from parts that a desktop toolkit such as Qt supplies ready-made, and its controls are
   web controls, not the Windows ones.
4. **A network server that drives hardware.** The engine's outputs may drive connected equipment, and its server
   accepts connections from browsers, in which any open page can try to open a WebSocket to it. RFC 6455 asks a server
   meant for certain sites only to check the `Origin` header of each handshake and refuse others with 403 Forbidden
   [SW25], and OWASP lists cross-site WebSocket hijacking among the main attacks [SW26]. Chrome 142 added a permission
   prompt for public pages that reach the local network or loopback [SW27], which narrows the risk in that browser but
   does not replace the server's own origin check, token and binding to localhost by default.
5. **Plain HTTP on the LAN is not a secure context.** A page from `http://localhost` is a secure context, but a page
   from a LAN address over plain HTTP is not [SW28]. Features reserved to secure contexts include the Async Clipboard
   API, the File System API, notifications, the screen wake lock, WebCodecs, WebGPU and Web Crypto [SW29], so a remote
   page served this way cannot use WebGPU for plots (WebGL is not on the list), raise system notifications for alarms
   or keep the screen awake. HTTPS on a LAN needs a certificate that the browsers trust.
6. **Files belong to the engine's PC.** Recordings and spectra are written where the engine runs; a remote page gets
   them as downloads. Writing to a file the user picks needs `showSaveFilePicker()`, which is experimental, limited to
   secure contexts and "not Baseline because it does not work in some of the most widely-used browsers" [SW30].
7. **The browser manages the page's life.** In a hidden page, Chrome runs timers at most once per second, and once per
   minute after five minutes hidden when the page is silent and its timers are chained [SW31]; animation frames pause in
   background tabs [SW32]; and a hidden page can be frozen or discarded without any event [SW33]. Nothing measured is
   lost, because the engine accumulates, but any logic placed in the page (a sweep sequence, an alarm, a timed run)
   stops with it. All such logic belongs in the engine, and a reopened page must rebuild its view from the engine's
   state.
8. **A desktop wrapper does not remove the differences.** Wrapped as a desktop program with Tauri, the page runs in
   WebView2, which is Chromium, on Windows and in WebKit on Linux [SW34], so the interface must work on two browser
   engines.

Its advantages are those of the web: the same interface locally and remotely, any device with a browser and nothing to
install, several viewers at once, good developer tools, and an interface that can be reloaded while the engine runs.
As the only interface it is limited; it suits a headless computer next to a detector, and in the suggested layout it is
an optional second client for monitoring and simple control.

**Native engine inside the window's process.** The engine is an extension module whose threads never touch the
interpreter, so there is no dead time while the process lives. The window and the measurement share one fate, however,
and every remote client needs a server inside the window's process.

**Between the processes.** Locally, raw blocks and results travel through named shared memory of the operating system,
which Python maps as NumPy arrays without copying through `multiprocessing.shared_memory` [SW21], and a local socket
or pipe carries commands and notices. A browser receives the same results through a WebSocket. Table 11 puts the cost
of such a hand-over near 0.1 ms. The engine can be written in C++ or in Rust: both reach WASAPI and ALSA directly; C++
can use the Microsoft and Steinberg SDK headers as they are, while Rust adds compile-time memory safety; cpal, the Rust
audio library of Table 5, showed no exclusive mode in this survey (Section 10). Parts with permissive licences exist
for either: pocketfft (BSD-3-Clause) for the FFT [SW15], and the WebSocket libraries above.

### 13.7 The suggested combination

The suggestion follows from Sections 13.1 to 13.6 and from the requirements of zero dead time, a responsive window and
a later permissive licence. The choice is left open.

1. **The layout of Figure 16 as the goal, the layout of Figure 17 as the way there.** The native capture process with
   the raw ring buffer in shared memory and the raw recording comes first, with all processing in a Python process.
   Algorithms then change quickly, recordings allow replays, and Eq. (21) already guarantees zero dead time. Each
   algorithm moves into the engine once it is settled; the Python version stays as the reference, and recorded files
   check that both give the same output. The window does not change, because both layouts publish their results
   through the same shared-memory format.
2. **The native engine, in C++ written in a C-like style (Section 13.12).** It captures in the exclusive mode with a
   long buffer polled
   every few milliseconds, if the
   driver grants it, and otherwise in the event-driven mode (Section 13.1), with MMCSS priority; on Linux it opens an
   ALSA `hw:` device. It keeps every block's device position, time stamp and gap flag, holds a raw ring buffer of tens
   of seconds (Eq. 17: 15 MB per 10 s), records the raw stream on request, plays stimuli on the same device, and serves
   results and commands. ASIO is a build option under the SDK's GPLv3 option (point 6).
3. **The processing rules.** Stream processing with the filter state carried between blocks and with contiguous,
   overlapping segments. Every consumer checks its read position against the writer and reports an overflow separately
   from driver gaps. Measurement data accumulate in the engine (or, in the first stage, in the processing process), and
   display data are latest-wins. The engine never waits for a client. Python processes hold small heaps and call
   `gc.freeze()` after start-up.
4. **One interface, chosen by its look.** If a web interface is wanted at all, a single web interface served by a
   Python service is less work than a window plus a page and is the same at the desk and on the network
   (Section 13.9). If the Windows controls of a desktop toolkit matter more, the interface is a PySide6 window, not
   PyQt: PyQt is available only under the GPLv3 or a commercial licence, "not available under the LGPL" [SW22], so a
   distributed program that uses it falls under the GPL's terms as a whole, while PySide6 offers the same Qt API under
   the LGPLv3 [SW7; SW9]. PyQtGraph (MIT) works with either; histograms are drawn unfilled or a few times per second,
   spectra up to every frame (Table 11).
5. **Remote use.** With the web interface it is built in; with the PySide6 window it goes through a gateway built on
   the window's client library (Section 13.8). Either server listens on localhost by default and accepts LAN clients
   only when switched on and given a token; the traffic of Eq. (20) is small.
6. **The licence: GPLv3 accepted, so ASIO is planned.** The project accepts GPLv3, so ASIO comes in through the SDK's
   GPLv3 option, which needs no agreement with Steinberg; a build that includes it is distributed under GPLv3 with its
   source, and Steinberg's trademark rules apply to it as under either licence: no "ASIO" in the product name, the
   trademark sentence in credits and documentation, and the logo in the dialog that switches ASIO on (Section 10).
   Private use carries no conditions, since GPLv3 covers only copies conveyed to others. The other parts (WASAPI and
   ALSA, pocketfft, a permissively licensed WebSocket library, PySide6 under the LGPLv3, PyQtGraph under MIT) all fit a
   GPLv3 build, and a build without ASIO could still carry a permissive licence. The SDK stays outside the repository
   for now and is unpacked locally for builds with ASIO.
7. **WebAssembly only in the page, and only for small jobs.** The main processing stays in the engine. In a web
   interface, WebAssembly is kept for small rendering helpers and data decoding, after plain JavaScript and the
   browser's own typed arrays and decompression have been tried (Section 13.11).

### 13.8 A web interface beside the window

A browser interface is worth having for a measurement left running in another room or followed from a tablet, so it
matters how much work it adds to the suggested layout. It adds little, provided the program is built for it from the
start: everything except the page itself is shared with the desktop window.

**What makes a second interface cheap.** Four rules decide it:

1. **The interfaces are views.** All state and all logic live in the engine (in the first stage, in the processing
   process of Figure 17): settings, run control, sweep sequences, timed runs, accumulated histograms and spectra. An
   interface only sends commands and shows snapshots.
2. **One client library.** A Python package connects to the engine, reads snapshots from shared memory, sends commands
   and receives state changes. The window uses only this package, with no shortcuts into the engine.
3. **One message format.** Commands and state travel as small JSON messages, arrays as binary frames: a short header
   (sequence number, time, type, shape) followed by the raw bytes. The same format serves the local socket and a
   WebSocket, so a browser could later talk to the engine directly.
4. **Analysis without Qt.** Fits, energy calibration and other tools live in a Python package that imports no Qt, so
   the window and a gateway call the same functions.

A second interface then needs a gateway process and the page. The gateway is a Python process that uses the client
library like the window does and serves the browser over HTTP and WebSocket, as in Figure 20. What becomes hard is any
logic left in the window, such as a sequence driven by a Qt timer or calibration state held in widgets: it has to be
moved into the engine before a second interface can share it.

![Figure 20](figures/layout_two_interfaces.png)

*Figure 20. One engine with two interfaces. The window process and a gateway process both use the same client library
and analysis package; the gateway serves a browser page with binary WebSocket frames and checks the origin and an
access token. Drawing: `scripts_archive/fig_process_layouts.py`.*

**Four ways to build the page.** Table 14 compares them.

*Table 14. Ways to add a web interface to the suggested layout; licences as read on 7 December 2026 [SW17; SW24;
SW35–SW40].*

| Route | What is new | What is reused | Live updates | Licences | Verdict |
|---|---|---|---|---|---|
| Python gateway with a hand-written page | Gateway (aiohttp or FastAPI) and a page in JavaScript with a plot library such as uPlot | Client library, analysis package, message format | Binary WebSocket frames, pushed by the gateway | aiohttp Apache-2.0, FastAPI MIT, uPlot MIT | Suggested |
| Python gateway with a Python web-interface framework | The interface, written in Python | As above | Bokeh and Panel push new data from periodic callbacks; NiceGUI keeps a WebSocket open and refreshes from a timer; Dash polls with an interval component or uses WebSocket callbacks; Streamlit reruns the whole script on each update | Bokeh and Panel BSD-3-Clause, NiceGUI MIT, Dash MIT, Streamlit Apache-2.0 | Good for a quick monitor |
| The engine serves the page itself (Figure 18) | Web server, authentication and display logic in native code, and the page | Message format | Binary WebSocket frames from the engine | Boost.Beast BSL-1.0, IXWebSocket BSD-3-Clause | Limited: no Python tools behind the page |
| A notebook served on the LAN | Notebook cells | Client library, analysis package | Whatever the notebook's widgets offer | — | For exploration, not an instrument interface |

The second route avoids JavaScript altogether, at the price of the framework's look and its plotting speed, which was
not measured here. Bokeh's and Panel's documentation shows data streamed into browser plots from a periodic Python
callback [SW35; SW36]; NiceGUI runs on FastAPI, keeps a WebSocket open after the page loads and offers a timer that
refreshes "even every 10 ms" [SW37]; Dash updates through its `dcc.Interval` component, or through WebSocket callbacks
with a FastAPI or Quart back end [SW38]. Streamlit "reruns your entire Python script from top to bottom" whenever
something must change on the screen [SW39], which suits dashboards better than plots refreshed many times per second.

**What the gateway costs.** The script `scripts_archive/web_gateway_benchmark.py` measured the encoding of a snapshot
and a WebSocket hop between two processes on the same machine as Table 9; Table 15 gives the results.

*Table 15. Encoding a snapshot and sending it through a WebSocket (aiohttp) between two processes on one PC, two runs
(`research_records/web_gateway_benchmark_output.txt`). The browser's own decoding and drawing are not included.*

| Quantity | Two 4096-point spectra, 32-bit floats | 8192-channel histogram, 32-bit counts |
|---|---|---|
| Encode: raw bytes behind a 24-byte header | 0.003–0.006 ms, 32 kB | 0.003 ms, 32 kB |
| Encode: MessagePack of the raw bytes | 0.003 ms, 32 kB | 0.003 ms, 32 kB |
| Encode: orjson with its NumPy option | 0.22 ms, 111 kB | 0.013–0.014 ms, 24 kB |
| Encode: JSON from the standard library | 5.8–6.5 ms, 188 kB | 0.48–0.49 ms, 32 kB |
| WebSocket hop, binary frame, one every 2 ms, encoding and decoding included | median 0.42–0.44 ms, worst 2.2–4.1 ms | — |
| WebSocket hop, JSON frame, one every 20 ms, encoding and decoding included | median 17.6 ms, worst 39 ms | — |

Arrays should therefore travel as binary frames, with JSON kept for commands and state: the spectra encode about a thousand
times faster as raw bytes than as JSON and take a sixth of the space, and a JSON frame with its Python encoding and decoding
took 40 times longer to arrive than a binary one. With binary frames the gateway adds to the hand-over of Eq. (22)

$$
\tau_\mathrm{gw} = \tau_\mathrm{shm} + \tau_\mathrm{enc} + \tau_\mathrm{ws}, \tag{23}
$$

the shared-memory hand-over $\tau_\mathrm{shm}$ from the engine (Table 11), the encoding $\tau_\mathrm{enc}$ and the
WebSocket hop $\tau_\mathrm{ws}$, which is $\tau_\mathrm{gw} = (0.13 + 0.003 + 0.43)\ \mathrm{ms} = 0.56$ ms in the median,
against display totals of 42 to 128 ms (Table 12); a LAN adds its own delay. The traffic is that of Eq. (20).

**Security and licence.** The gateway is the only process that faces the network. It checks the `Origin` header and an
access token, and it can be stopped without touching the measurement, while the engine's local socket never leaves the
PC (Section 13.6). All the parts named in Table 14 carry permissive licences, so a web interface does not stand in the
way of a later MIT release.

### 13.9 One web interface instead of two

If a web interface is wanted at all, the desktop window is no longer required: the Python layer that serves the page
can serve it locally as well, and one interface then covers the desk and the network. Figure 21 shows this layout. It
keeps everything that Sections 13.5 and 13.6 asked of the engine, so dead time and latency are unchanged; what changes
is the interface, which Table 16 compares with the PySide6 window.

![Figure 21](figures/layout_web_only.png)

*Figure 21. One engine, one Python service and one web interface. The service holds the client library, the analysis
package and the web server; the same page runs in a desktop window (pywebview) or a local browser, and in a browser on
another PC or a tablet. Drawing: `scripts_archive/fig_process_layouts.py`.*

The Python service removes the first of the eight disadvantages listed in Section 13.6, because the analysis tools stay
in Python behind the page. For local use it also removes the fifth and the sixth, because a page from
`http://localhost` is a secure context [SW28] and the files are on the same PC. The second, third, fourth, seventh and
eighth remain: every displayed array crosses a protocol, the page is written in a second technology, the service is a
network server, the browser manages the page's life, and the page must work on more than one browser engine.

*Table 16. The PySide6 window against one web interface, both on the engine of Figure 16 with a Python layer; times
from Tables 11 and 15.*

| Aspect | PySide6 window (with a gateway for remote use) | One web interface through a Python service |
|---|---|---|
| Interfaces to build | Two if remote use is wanted: the window and a page | One page for local and remote use |
| Languages of the interface | Python | JavaScript or TypeScript, or Python with a web-interface framework (Section 13.8) |
| Controls | Qt Widgets in the Windows style | Web controls styled by the page |
| Drawing per update | 5.5–18 ms measured (PyQtGraph, offscreen software raster) | Not measured; uPlot states 166 650 points in 25 ms from a cold start [SW44] |
| Spectrograms and colour-graded displays | PyQtGraph images with a lookup table, or VisPy on the graphics card (Section 13.10) | WebGL textures with the colour map in a shader (Section 13.10) |
| Raw data for zooming | Read directly from shared memory | Requested from the service and sent as a binary frame, about 0.4 ms per hop |
| Desktop features | Native file dialogs, menus, docked panels, tables | Native file dialogs and a desktop window through pywebview [SW43]; docked panels need a layout library |
| Remote use | Through the gateway of Section 13.8 and its page | Built in |
| Network exposure when used locally | None | A server on localhost, with origin check and token |
| Linux | The same code | The same page; pywebview uses WebKit through GTK, or Qt [SW42], so a second browser engine to test |
| Dead time and latency | Set by the engine (Sections 13.5 and 13.6) | The same |
| Licences | PySide6 LGPLv3, PyQtGraph MIT | pywebview BSD-3-Clause [SW41], aiohttp Apache-2.0, uPlot MIT |

pywebview opens the page in a native window without a browser frame and does not bundle "a heavy GUI toolkit or web
renderer" [SW41]: on Windows it uses the Edge (Chromium) runtime through Windows Forms, on Linux WebKit through GTK or
Qt's web engine [SW42]. Its Qt recipe installs PyQt5 [SW42], so the GTK route keeps a permissive licence simpler. Its
`create_file_dialog` opens native open, folder and save dialogs from Python [SW43].

The browser's own decoding and drawing speed is not measured here. The script `scripts_archive/browser_draw_benchmark.py`
measures it: a local Python server (127.0.0.1 only) sends spectra, a histogram and a reduced trace as binary frames 30
times per second to a test page, which draws them with the Canvas 2D API and reports its decoding and drawing times. Its
page has to be open in a visible browser window while it runs, because a covered or background window slows the
drawing.

Two interfaces are therefore needed only if both the Windows look of a desktop toolkit and access from a browser are
wanted. If the web is wanted anyway, one web interface is less work and is the same at the desk and on the network; the
price is web controls instead of Windows controls, a second technology for the page, a server on localhost that must
check its clients, and a drawing speed that is still to be measured.

### 13.10 Spectrograms and colour-graded displays

Two displays are images rather than curves. A spectrogram, or waterfall, stacks one spectrum per row. A colour-graded
display, the persistence or density view of digital oscilloscopes and real-time spectrum analysers, counts how often
each pixel of a trace or spectrum was hit and maps the counts to colours. Both grow from every trace or every FFT, so
for a web interface two questions decide whether they work: where the image is accumulated, and how much of it crosses
the network.

**Accumulation belongs in the engine.** A density map that is meant as a measurement must include every trace, and only
the engine sees every trace; the page sees only what is sent to it, and the browser slows or stops it when it is hidden
(Section 13.6, point 7). The engine therefore accumulates, and Table 17 shows that this is cheap even in NumPy: binning
one second of samples into a 1600 × 512 map takes 0.8 % of one core, binning 94 spectra per second of 4097 bins into a
4097 × 512 map 2.1 %, and the decay step of a persistence display 0.22 % at 30 frames per second. A spectrogram row
from an 8192-point FFT costs 0.11 ms, 1.0 % of one core at 93.75 rows per second (75 % overlap at 192 kHz).

*Table 17. The Python side of spectrograms and colour-graded displays: medians, with the worst value where it matters
(`scripts_archive/image_display_benchmark.py`, `research_records/image_display_benchmark_output.txt`; parts A and B
ran twice, the rest once).*

| Step | Size | Time | Load or result |
|---|---|---|---|
| Spectrogram row: 8192-point FFT, Hann window, dB, 8-bit | 4097 bins | 0.11 ms (worst 3.3–5.9 ms) | 1.0 % of one core at 93.75 rows/s |
| Density map of one second of samples (`numpy.bincount`) | 1600 × 512 | 8.1–8.3 ms | 0.8 % of one core |
| Density map of one second of spectra | 4097 × 512, 94 spectra | 20.8–21.5 ms | 2.1 % of one core |
| Persistence decay, one frame | 1600 × 512, 32-bit float | 0.074 ms | 0.22 % of one core at 30 frames/s |
| Colour mapping on the CPU (256-entry RGBA table) | 1024 × 512 | 6.0 ms | — |
| The same | 2048 × 1024 | 23.6 ms | — |
| zlib, level 1, 8-bit log-scaled density snapshot | 1024 × 512, 512 kB | 5.9 ms | 149 kB |
| zlib, level 6, the same snapshot | 1024 × 512, 512 kB | 38 ms | 117 kB |
| zlib, level 1, a noisy 8-bit spectrogram row | 4097 bins, 4 kB | 0.13 ms | 3.06 kB |
| PyQtGraph ImageItem, set image and paint 800 × 400 px (offscreen software raster): spectrogram, 8-bit | 1024 × 4096 | 1.6 ms (18.5 ms with automatic downsampling) | — |
| The same, 32-bit float | 1024 × 4096 | 10.1 ms (16.1 ms downsampled) | — |
| The same, density map, 32-bit float | 512 × 1600 | 3.4 ms (7.7 ms downsampled) | — |

**Three ways to bring the image to the page.** Figure 22 draws the suggested path, Figure 23 colouring in the
service, and Figure 24 accumulation in the page.

![Figure 22](figures/image_path_gpu_page.png)

*Figure 22. The suggested image path: the engine accumulates every trace and spectrum; the service sends each new
spectrogram row and a density snapshot at display rate as 8-bit values; the page keeps them as WebGL textures, and a
shader applies the levels and the colour map. Drawing: `scripts_archive/fig_image_paths.py`.*

![Figure 23](figures/image_path_server_color.png)

*Figure 23. The service applies levels and colour map on the CPU and sends coloured images, which the page draws as
they are. Drawing: `scripts_archive/fig_image_paths.py`.*

![Figure 24](figures/image_path_page_accum.png)

*Figure 24. Every trace and spectrum is forwarded to the page, which accumulates in JavaScript. Drawing:
`scripts_archive/fig_image_paths.py`.*

In the suggested path the values travel as 8 bits per pixel: the spectrogram in dB and the density map in log counts,
both scaled to the display range. The page writes each new row into one line of a texture used as a ring, which
`texSubImage2D` updates without resending the rest [SW46], and replaces the density texture when a snapshot arrives. A
shader then looks up levels and colour map on the graphics card, so a new colour map or new levels need no new data.
WebGL 2 has been available across browsers since September 2021 [SW45], it is not among the features reserved to secure
contexts [SW29], and its 8-bit single-channel texture format `R8` can be filtered, while the 32-bit float format `R32F`
needs the `OES_texture_float_linear` extension for linear filtering [SW46; SW47]. Textures of 4096 pixels on a side work
on effectively all systems [SW48], which covers a spectrogram of 4096 bins and 4096 rows; a longer history stays in the
service, which sends a screen-sized view when the user scrolls back. A plain waterfall does not even need WebGL:
OpenWebRX, a web receiver for software-defined radios, draws each new spectrum as one line of a Canvas 2D image with
`createImageData` and `putImageData` [SW49].

Colouring in the service (Figure 23) costs 6–24 ms per frame in NumPy (Table 17), sends four times the data as RGBA
unless the image is compressed, and every change of colour map or levels has to recolour and resend the images.
Accumulating in the page (Figure 24) sends every trace across the network and loses the accumulation whenever the page
is hidden, throttled or reloaded, so it fails the zero-dead-time requirement of Section 13.5.

**How much crosses the network.** Spectrogram rows arrive at the rate

$$
R_\mathrm{row} = N_\mathrm{bins}\,b\,f_\mathrm{row}, \tag{24}
$$

with $N_\mathrm{bins}$ bins per row, $b$ bytes per value and $f_\mathrm{row}$ rows per second. An 8192-point FFT with
75 % overlap at 192 kHz advances by 2048 samples, so
$f_\mathrm{row} = 192\,000/2048\ \mathrm{s^{-1}} = 93.75\ \mathrm{s^{-1}}$, and 4097 bins of one byte give
$R_\mathrm{row} = 4097 \times 1\ \mathrm{B} \times 93.75\ \mathrm{s^{-1}} = 384$ kB/s, or 3.1 Mbit/s. As 32-bit
floats the rows need 12.3 Mbit/s, and reduced to 1600 screen columns of one byte 1.2 Mbit/s. Density snapshots need

$$
R_\mathrm{snap} = N_x\,N_y\,b\,f_\mathrm{frame}\,c, \tag{25}
$$

with $N_x \times N_y$ the map size, $f_\mathrm{frame}$ snapshots per second and $c$ the fraction left after compression.
A 1600 × 512 map of one byte per pixel at 30 snapshots per second gives
$R_\mathrm{snap} = 1600 \times 512 \times 1\ \mathrm{B} \times 30\ \mathrm{s^{-1}} = 24.6$ MB/s, or 197 Mbit/s,
uncompressed; at 10 per second it is 65.5 Mbit/s. zlib at level 1 compressed the synthetic snapshot of Table 17 to
$c = 149/512 = 0.29$ in 5.9 ms, which brings the two rates to 57 and 19 Mbit/s; level 6 compresses further but takes
38 ms per snapshot. Figure 25 sets these rates against nominal Ethernet line rates.

![Figure 25](figures/image_data_rates.png)

*Figure 25. Data rates of spectrogram rows and density snapshots sent to a page (Eqs. 24 and 25), with the raw
two-channel stream of Eq. (16) for comparison and the nominal line rates of 100 Mbit/s and 1 Gbit/s Ethernet. The
compressed rates use the ratio measured on one synthetic snapshot. Drawing: `scripts_archive/fig_image_data_rates.py`.*

On the same PC, in a pywebview window or a local browser, none of these rates is a problem. Over the LAN, spectrograms
are easy, but a full-size colour-graded display at 30 snapshots per second exceeds a 100 Mbit/s link uncompressed, so a
remote view uses fewer snapshots, compression or a smaller map, while the engine keeps accumulating at full rate.

**The desktop side for comparison.** PyQtGraph paints a 1024 × 4096 spectrogram in 1.6 ms when the image is 8-bit with
a lookup table, and in 10 ms from 32-bit floats, which it first scales to 8 bits (Table 17); its documentation
recommends 8-bit lookup tables of at most 256 entries for speed [SW51]. VisPy (BSD-3-Clause) draws images and large
data sets through OpenGL on the graphics card inside Qt [SW50], the desktop counterpart of the shader path of Figure 22.

So a web interface can show spectrograms and colour-graded displays, and with the colour map in a shader it is well
suited to them. It needs the accumulation in the engine, 8-bit values on the wire, shader code or a library that wraps
it, and, for colour-graded displays viewed over the LAN, a lower snapshot rate or compression. The browser's own texture
upload and shader time are not measured here.

### 13.11 WebAssembly for processing

WebAssembly is a compact binary instruction format that browsers, and stand-alone runtimes outside browsers, compile
to machine code; C, C++ and Rust compile to it. It suggests a more aggressive design, in which the browser itself does
the signal processing. This section checks what WebAssembly offers, measures one kernel, and places it in three
positions: as the processing core in the page, as a helper for the page's own work, and as a plug-in format inside the
native engine.

**What the platform offers.** 128-bit SIMD instructions run in Chrome from version 91, Firefox 89 and Safari 16.4, and
threads in Chrome 74, Firefox 79 and Safari 14.1 [SW52]. Threads share memory through `SharedArrayBuffer`, which a page
may use only in a secure context that is also cross-origin isolated [SW53]; a page served over plain HTTP from a LAN
address is neither (Section 13.6), so it runs WebAssembly on one thread. WebAssembly code manages its own linear memory
and needs no garbage collector [SW54]. On speed, Jangda and co-workers found small scientific kernels compiled to
WebAssembly about 10 % slower than native code, as earlier work had reported, but whole programs from the SPEC CPU
suite 45 % (Firefox) to 55 % (Chrome) slower on average, and up to 2.08 and 2.5 times slower [SW54]; their study used
WebAssembly without SIMD or threads.

**One kernel measured.** No WebAssembly compiler is installed on the machine of Table 9, so the script
`scripts_archive/wasm_kernel_benchmark.py` writes a 207-byte module by hand, in the binary format of the specification
[SW58], with the per-sample loop of the pole-zero-corrected trapezoid of Section 13.2. It runs the module and the same
loop in JavaScript under Node.js 24, whose V8 engine is the one in Chromium-based browsers, and compares them with the
numba loop and the vectorised NumPy form; no browser was used. Table 18 and Figure 26 give two runs.

*Table 18. One second of a 192 kHz signal through the pole-zero trapezoid (64-bit floats), medians of 60 repetitions,
range over two runs (`research_records/wasm_kernel_benchmark_output.txt`). All four outputs agree: WebAssembly and
JavaScript exactly, numba and NumPy exactly, and the loop against the vectorised form to $5.5 \times 10^{-11}$ relative.*

| Implementation | Time per second of data | First call, including compilation | Load at 192 kHz |
|---|---|---|---|
| WebAssembly, hand-assembled, Node.js (V8) | 0.37–0.58 ms | 1.7–2.6 ms | 0.04–0.06 % of one core |
| JavaScript loop, Node.js (V8) | 0.85–0.95 ms | 3.9–4.3 ms | 0.09–0.10 % |
| numba loop, Python | 0.51–0.69 ms | 0.79–1.21 s | 0.05–0.07 % |
| NumPy, vectorised, Python | 3.1–5.6 ms | — | 0.3–0.6 % |

![Figure 26](figures/wasm_kernel_speed.png)

*Figure 26. The times of Table 18: each bar spans the medians of the two runs and the dot marks their mean. Drawing:
`scripts_archive/fig_wasm_kernel_speed.py`.*

For a loop of this kind, WebAssembly runs as fast as numba and twice as fast as plain JavaScript, and it starts in
milliseconds where numba compiles for about a second. Speed is therefore not what decides where WebAssembly belongs;
the requirements of Sections 13.5 and 13.6 do. Figure 27 shows WebAssembly as the processing core in the page,
Figure 28 as a helper for the page's own work, and Figure 29 as a plug-in format inside the engine.

![Figure 27](figures/wasm_in_page_processing.png)

*Figure 27. WebAssembly as the processing core in the page: the engine only captures, and every viewer receives the
raw stream and processes it in a worker. Drawing: `scripts_archive/fig_wasm_designs.py`.*

![Figure 28](figures/wasm_page_helpers.png)

*Figure 28. The chosen role: the engine keeps capture, processing and accumulation, and the page uses WebAssembly only
for small rendering help and data decoding on what it receives. Drawing: `scripts_archive/fig_wasm_designs.py`.*

![Figure 29](figures/wasm_engine_plugins.png)

*Figure 29. WebAssembly plug-ins inside the native engine, set aside: an embedded runtime would pass blocks of samples
to processing stages compiled to WebAssembly and keep their state, and a new version of a stage could be loaded while
the capture runs. Drawing: `scripts_archive/fig_wasm_designs.py`.*

**In the page, as the processing core (Figure 27): rejected.** The computation would fit, but the measurement would
then live in a page. The browser throttles, freezes or discards hidden pages (Section 13.6, point 7), so results and
accumulations stop or vanish with the page; every viewer needs the raw stream of Eq. (16), 12.3 Mbit/s each, and
repeats the processing; over plain HTTP on the LAN the page has one thread; and the capture stays native in any case
(Section 13.3). Zero dead time could not be guaranteed.

**In the page, for small jobs (Figure 28): chosen.** With the engine authoritative, WebAssembly is kept for the page's
own small jobs on what it receives: rendering help, such as reducing a raw snippet for a zoom or colouring an image
where WebGL is missing, and data decoding. Much of this needs no WebAssembly at all. A binary frame becomes an array
without copying through a typed-array view, provided the frame is little-endian, since typed arrays use the platform's
byte order and only a `DataView` reads a stated one [SW60], and provided the header is a multiple of 8 bytes long,
since a `Float64Array` view at an offset that is not a multiple of 8 is refused (checked below). Deflate and gzip data
are unpacked by the browser's own `DecompressionStream`, available across browsers since May 2023 [SW59]. The script
`scripts_archive/page_decoding_benchmark.js` timed the typical jobs in plain JavaScript under Node.js (V8, no browser);
Table 19 gives two runs.

*Table 19. Small page-side jobs in plain JavaScript under Node.js 24, medians of 50 repetitions and the worst value,
range over two runs (`research_records/page_decoding_benchmark_output.txt`).*

| Job | Median | Worst |
|---|---|---|
| Typed-array view on a binary frame of two 4096-point spectra (no copy) | 0.0002 ms | 0.01 ms |
| The same values read through a `DataView` with stated byte order | 0.02–0.03 ms | 0.8 ms |
| One second of two-channel 24-bit packed samples (1.15 MB) unpacked to 32-bit floats | 1.4 ms | 4.4–5.9 ms |
| `DecompressionStream("deflate")` of a 64 kB compressed 1024 × 512 density snapshot | 2.8 ms | 38–85 ms |
| `JSON.parse` of the two spectra as JSON text (181 kB) | 0.41–0.42 ms | 1.9–2.1 ms |
| Min-max reduction of one second of a 192 kHz trace to 1600 screen columns | 0.32–0.35 ms | 1.4–1.7 ms |
| Colour mapping of 1024 × 512 8-bit pixels through a 256-entry table | 0.79–0.81 ms | 2.2–2.7 ms |

Every job takes 3 ms or less in the median, well inside the 16.7 ms of a 60 Hz frame; the worst decompression times
come from setting up the stream and argue for one long-lived stream or decompression in a worker. With WebAssembly
about twice as fast as JavaScript on a tight loop (Table 18), it is worth adding where profiling shows a job approaching
a frame, for a format that the browser cannot decode, such as a bit-packed list of MCA events, or where the same
decoder should also run in the engine. Pyodide goes further than this role: CPython compiled to WebAssembly, with
NumPy, SciPy and Matplotlib ported (MPL-2.0) [SW57], could run the Python analysis package inside a page for offline
work, at the cost of a large download.

**Inside the engine, as a plug-in format (Figure 29): set aside.** The main processing is not done in WebAssembly. The
route remains documented because it is the one way found to change an algorithm during a long measurement without a
gap. Wasmtime (Apache-2.0) and Wasmer (MIT) embed a WebAssembly runtime in a native program [SW55; SW56], and both run
SIMD and threads [SW52]. Processing stages would then be modules compiled from Rust, C or C++, called by the engine once
per block, with three properties:

1. **Swapping without stopping.** A new version of a stage can be loaded while the capture runs, and switched in between
   two blocks; the raw ring buffer keeps every sample meanwhile, so changing an algorithm costs no dead time. The
   stage's state (filter memories, histograms) has to be handed over or rebuilt from the ring.
2. **Isolation.** A fault in a module stops that module with a trap instead of crashing the engine, so a buggy
   experimental stage cannot take the capture down with it.
3. **One implementation in two places.** The same module can run in the engine for live data and in a page (Figure 28)
   for recordings or remote re-analysis.

Its costs are a compiled language for the stages, an interface between host and modules to design, copies of each
block into the module's memory unless memory is shared, and a speed below native code for large programs [SW54]; the
runtimes' own speed was not measured here, since the test above ran in V8. Against the suggestion of Section 13.7, where
algorithms are prototyped in Python and later moved into native code, WebAssembly plug-ins would be a middle course:
compiled speed, reloading without stopping and isolation, but written in Rust, C or C++ rather than Python. The load of
Section 13.2 does not require them.

### 13.12 The language of the native engine

The engine is the part of the program that must never pause and never crash during a long measurement, and the part
that talks to the operating system's audio interfaces. Its language therefore matters more than that of any other
part. Three candidates came up in this survey: C++, C# and Rust. Figure 30 compares them on what the engine needs.

![Figure 30](figures/engine_language_matrix.png)

*Figure 30. C++, C# (.NET) and Rust for the native engine: real-time behaviour, access to the audio interfaces, and the
parts and practice around them. A half-filled circle means partly or with conditions: ALSA in C# through NAudio's
package, ASIO in Rust only as an optional build feature with the SDK, and C++ builds that fetch their libraries per
platform. Drawing: `scripts_archive/fig_engine_language_matrix.py`.*

**C# does not suit this part.** The engine exists to be the stage that never waits (Sections 13.5 and 13.6), and .NET
manages memory with a garbage collector. Even its low-latency modes keep collecting: `SustainedLowLatency` still runs
generation 0, 1 and background generation 2 collections, and under memory pressure `LowLatency` lets the collector
"briefly pause the application and disrupt a time-critical operation" [SW61]. A C# engine can avoid allocating in its
capture thread, but it then works against its runtime. C#'s real strengths, NAudio and Windows Forms, belong to the
whole-program stack of Section 13.4, and none of the open measurement engines found in this survey is written in C#.

**C++ and Rust both suit it.** Neither has a collector, both call WASAPI and ALSA directly, and both have permissively
licensed FFTs and WebSocket libraries. C++ uses Microsoft's samples and the ASIO SDK headers as they are, and Open Sound
Meter (Table 4) is an engine of this kind in C++. Its memory and threading errors, however, show up at run time, and
for this engine a crash is dead time. Rust is memory-safe by default, and "many concurrency errors are compile-time
errors in Rust rather than runtime errors" [SW62]; the engine has exactly that kind of structure, with a capture
thread, processing threads and a server thread sharing buffers.

**The Rust parts exist.** Table 20 lists them; all carry MIT or Apache-2.0 licences, so the engine can be released
under MIT. The wasapi crate covers shared and exclusive modes with event-driven and polled buffering [SW63], and its
`read_from_device` returns with every packet the discontinuity, silent and timestamp-error flags, the index of the
first frame and its timestamp in 100 ns units [SW63], which is what the gap detection and live time of Sections 1 and
11.3 need. CamillaDSP shows the whole pattern at work: an audio processing engine written in Rust that captures and
plays through ALSA, PulseAudio, PipeWire, Jack, WASAPI in shared and exclusive mode, ASIO and CoreAudio, runs its FFTs
with RustFFT and is controlled through a WebSocket server [SW67]. It is licensed under the GPLv3 or the MPL-2.0, and its
documentation states that a build with its ASIO feature falls under the GPLv3 alone because of the SDK [SW67], the same
conclusion as Section 10.

*Table 20. Rust crates for the engine, versions and licences as listed by crates.io on 7 December 2026 [SW68].*

| Crate | Role in the engine | Version | Licence |
|---|---|---|---|
| windows | Microsoft's bindings to the Windows API, including COM and MMCSS | 0.101.0 | MIT or Apache-2.0 |
| wasapi | WASAPI capture and playback, shared and exclusive, with packet flags, index and timestamp | 0.28.0 | MIT |
| alsa | ALSA access on Linux, `hw:` devices and xrun reports | 0.12.1 | Apache-2.0 or MIT |
| rtrb | Wait-free single-producer, single-consumer ring buffer [SW64] | 0.3.6 | MIT or Apache-2.0 |
| rustfft, realfft | FFT with automatic AVX or SSE4.1 [SW65]; real-input wrapper | 6.4.1, 3.5.1 | MIT or Apache-2.0; MIT |
| memmap2 | Shared memory between the engine and its clients | 0.9.12 | MIT or Apache-2.0 |
| tokio-tungstenite | WebSocket server for commands and remote clients | 0.30.0 | MIT |
| pyo3 | The capture module as a Python extension in the first stage (Section 13.7) [SW66] | 0.30.1 | MIT or Apache-2.0 |
| cpal with asio-sys | ASIO as an optional build feature, with the SDK fetched at build time | 0.18.2, 0.4.0 | Apache-2.0 |

**The engine's threads, and what Rust would check in them.** The engine has four kinds of thread or task: the capture
thread, the processing thread with its parallel channels, the results store that clients read, and the server tasks
that talk to the clients. Figure 31 draws them and the hand-over between each pair, and Table 21 gives each hand-over in
C-style C++ and as the Rust tool that would carry it.

![Figure 31](figures/engine_threads.png)

*Figure 31. The engine's threads and their hand-overs: a wait-free ring buffer from the capture thread to the
processing thread, an atomic swap of each finished snapshot into the results store, shared read access for the server
tasks, and commands back through a second ring buffer. Drawing: `scripts_archive/fig_engine_threads.py`.*

Safe Rust "guarantees an absence of data races", defined as two or more threads accessing the same memory at the same
time, at least one of them writing and at least one unsynchronised [SW69]. The guarantee works through the type system:
a value can move to another thread only if its type is marked `Send`, and be shared between threads only if it is
marked `Sync` [SW70], and data behind a lock cannot be reached without taking the lock, because "the type system won't
let us access the inner i32 otherwise" [SW70]. In Rust every hand-over of Figure 31 would be a type that the compiler
checks.

*Table 21. The hand-overs of Figure 31 in C-style C++ and in Rust; Rust crate licences from crates.io on 7 December
2026 [SW68].*

| Hand-over | In C-style C++ | Rust tool | What Rust's compiler would enforce |
|---|---|---|---|
| Capture to processing | A ring of samples in a `std::vector`, with `std::atomic<uint64_t>` write and read counts stored with release and loaded with acquire ordering (Section 13.13) | Wait-free single-producer, single-consumer ring buffer (rtrb, MIT or Apache-2.0): `RingBuffer::new` returns a `Producer` and a `Consumer`, each moved into its own thread [SW64] | Only one thread ever writes and only one reads |
| Processing to results store | A triple buffer: three snapshot slots and an atomic index exchanged when a snapshot is finished | Atomic swap of a finished snapshot behind a shared pointer (arc-swap, MIT or Apache-2.0) | A snapshot cannot be changed once it is shared |
| Results store to server tasks | Readers take the latest finished slot of the triple buffer | Shared read access to the current snapshot | Readers cannot write |
| Server tasks to processing | A second ring of fixed-size command records | Channel for commands (crossbeam-channel, MIT or Apache-2.0, or the standard library's) [SW70] | A message is moved to the receiver, not shared |
| Parallel channels inside the processing | One worker thread per group of channels, each writing only its own outputs, joined once per block | Data-parallel library (rayon, MIT or Apache-2.0), which "guarantees data-race freedom" [SW71], or scoped threads, which "can borrow non-'static data" because they are joined at the end of the scope [SW72] | Parallel parts cannot write the same data |
| Settings shared outside the capture thread | A settings record published like a snapshot; the capture thread takes no lock | Data behind a mutex [SW70] | The data is reached only through the lock |

Rust's checks stop there, and the rest remains design work. Deadlocks are explicitly "not considered unsafe" [SW73],
and "Rust does not prevent general race conditions", meaning wrong results from a wrong order of correct steps [SW69].
Nothing in the language stops the capture thread from waiting on a lock held by a lower-priority thread, or from
allocating memory, which can take an unpredictable time; the assert_no_alloc crate (BSD-1-Clause) flags allocations
inside a marked region and names audio callbacks as the case it is for [SW74]. Thread priority is set through MMCSS
with the windows crate, as in C++. Code inside the `unsafe` blocks of the audio and lock-free crates is correct only as
far as their authors made it. The same structure can be built in C++ with its standard threads, mutexes and atomics,
but there a data race is found only when it happens, for example by ThreadSanitizer, a run-time detector with a
typical slowdown of 5 to 15 times and 5 to 10 times the memory [SW75].

**What Rust costs.** Ownership and borrowing take time to learn; the calls into COM and ALSA are unsafe code, wrapped by
the crates; ASIO is reachable only as an optional build feature; and the numerical ecosystem is smaller than that of
C++ or Python. The last point weighs little in this design, because filter design and fitting stay in Python: Python
designs a filter with SciPy and sends its coefficients, and the engine only runs it.

**The choice: C++ in a C-like style.** The engine is written in C++ kept close to C: plain structures and functions,
memory allocated once at start-up, fixed-size buffers, few templates, and no exceptions in the real-time threads. The
audio interfaces suit this style: ALSA is a C library, WASAPI a COM interface of plain function tables, and the ASIO SDK
a small C++ interface. What Rust would check at compile time is covered here by design and by tools: each hand-over of
Table 21 is written once, as a small and separately tested piece; the capture thread keeps two rules, no lock and no
allocation; and the test builds use sanitizers. On Windows that means MSVC's AddressSanitizer, which finds memory
errors but cannot be combined with `/RTC`, incremental linking or edit-and-continue [SW81]. ThreadSanitizer, which finds
data races, runs only on Linux, macOS, Android and the BSDs [SW75], so the platform-independent core (ring buffer,
oscillator, processing) is also built and run under it in WSL2, the Linux environment of Windows, installed with
`wsl --install` [SW80]. Rust remains the alternative if compile-time checks come to matter more than a familiar
language, and C# belongs to a Windows-only whole program (Section 13.4), not to the engine.

### 13.13 Keeping the phase through the ring buffer

A lock-in, a frequency-response measurement or any coherent average multiplies each sample by a reference whose phase
must belong to that sample's true instant. If the program loses or repeats $k$ samples and does not notice, every
later reference value is off by

$$
\delta\varphi = \frac{2\pi f_r k}{f_s}, \tag{26}
$$

with $f_r$ the reference frequency and $f_s$ the sample rate. One sample at $f_r = 1$ kHz and $f_s = 192$ kHz gives
$\delta\varphi = 2\pi \times 1000/192\,000 = 0.0327$ rad, or 1.9°, and the error stays until the program resynchronises.
Phase is therefore kept by one rule: every sample carries its absolute index, counted by the device, from the packet to
the lock-in. Figure 32 shows the path.

![Figure 32](figures/phase_ring.png)

*Figure 32. The ring buffer that keeps every sample's index: the capture thread checks each packet's device position
against its own 64-bit count and fills a gap with zeros, the ring holds the samples and a record per block, lossless
readers and a lossy tap keep their own counts, and the lock-in computes its reference phase from the index. Drawing:
`scripts_archive/fig_phase_ring.py`.*

**One index from the device to the lock-in.** The reference phase of sample $n$ is

$$
\varphi(n) = \frac{2\pi f_r n}{f_s} + \varphi_0, \tag{27}
$$

with $n$ the number of samples since the stream started and $\varphi_0$ the phase at $n = 0$. WASAPI gives this number
directly: the device position of the first frame of each packet, "expressed as the number of audio frames from the start
of the stream", in a 64-bit integer [M7]; ASIO passes a sample position with each buffer [S5]. The capture thread keeps
its own 64-bit write count and compares it with every packet's position. If the position is ahead of the count, samples
were lost: the thread writes that many zero samples, so that the count again equals the device's index, and adds a
block record that marks the range as a gap, with the discontinuity and time-stamp flags of the packet. A position
behind the count should not occur and is treated as a fault: the stream is resynchronised and the event logged. The
lock-in then marks its outputs as invalid from the gap until its low-pass filter has settled, 16.6 ms for the
100 Hz filter of Table 12, and the live time (Eq. 2) loses the gap.

**64-bit counts, never 32-bit.** A $B$-bit sample count wraps after

$$
T_\mathrm{wrap} = \frac{2^B}{f_s}, \tag{28}
$$

which for $B = 32$ at 192 kHz is $2^{32}/192\,000\ \mathrm{s^{-1}} = 22\,370$ s, or 6.2 hours, so an overnight run would
wrap; for $B = 64$ it is $3.0 \times 10^6$ years. Every count in the engine, written, read and recorded, is 64-bit, as
WASAPI's own positions are [M7].

**The ring itself.** The ring uses the C++ standard library: a `std::vector` allocated once at start-up holds the
samples, and `std::atomic<uint64_t>` holds the counts. It holds a power-of-two number of samples, and the slot of sample
$n$ is $n$ modulo the size, a bit mask. The capture thread writes the samples of a packet, then stores its new count with release ordering; a
reader loads that count with acquire ordering, processes the samples up to it, and stores its own read count with
release ordering. Release and acquire make every write before the store visible to the thread that loads it [SW76],
and a compile-time check of `std::atomic<uint64_t>::is_always_lock_free` confirms that the 64-bit counts need no hidden
lock [SW78]. A parallel ring of block records carries, for every packet, its first index, device position, time stamp,
frame count and flags. The prototype `../engine/src/ring.h` implements the sample ring, with a check runner for
wrap-around, counts above $2^{32}$, gap filling and two threads. Two kinds of reader use the ring:

1. **Lossless readers**, the processing thread and the recorder. If a packet would overwrite samples that one of them
   has not yet read, the capture thread neither waits nor overwrites: it refuses the packet and records the loss. The
   next packet's device position then shows the missing range as a gap, which is filled with zeros as soon as the reader
   has made room, so the count again equals the device index and a block record marks the range. With a ring of 10 s
   (Eq. 17) this happens only if a reader stalls for that long.
2. **Lossy readers**, such as a Python tap for experiments. The capture thread ignores them. Such a reader checks the
   write count before and after copying a range; if the writer has meanwhile passed the start of the range by more than
   the ring's size, the copy is discarded, and because all counts are absolute the reader knows how many samples it
   missed.

**The reference from the index, not from an accumulator.** Equation (27) can be evaluated in several ways, and they
differ greatly over a long run. The script `scripts_archive/phase_tracking_checks.py` compares them at $f_s = 192$ kHz
and $f_r = 1234.5678$ Hz, running the accumulators sample by sample for one hour of samples; Table 22 and Figure 33 give
the errors against an exact integer oscillator. An integer oscillator, a numerically controlled oscillator (NCO) as in
direct digital synthesis, holds the phase as a $B$-bit integer $A(n) = n\,D \bmod 2^B$ with the step
$D = \mathrm{round}(f_r\,2^B/f_s)$; its frequency $D f_s/2^B$ differs from $f_r$ by at most $f_s/2^{B+1}$, so its phase
drifts by at most

$$
|\delta\varphi(t)| \le 2\pi\,\frac{f_s}{2^{B+1}}\,t \tag{29}
$$

after a time $t$. For $B = 32$ the bound is $2\pi \times 2.24 \times 10^{-5}\ \mathrm{Hz} \times 3600\ \mathrm{s} = 0.51$
rad after an hour (0.20 rad for the frequency of Table 22); for $B = 64$ it is
$2\pi \times 5.2 \times 10^{-15}\ \mathrm{Hz} \times 86\,400\ \mathrm{s} = 2.8 \times 10^{-9}$ rad after a day. In C and
C++ a 64-bit unsigned multiplication wraps modulo $2^{64}$ by definition [SW77], so $A(n)$ is one line of code.

*Table 22. Phase error of the reference against an exact 64-bit integer oscillator, in rad, at $f_s = 192$ kHz and
$f_r = 1234.5678$ Hz (`research_records/phase_tracking_checks_output.txt`). The accumulators add the phase step at every
sample and wrap at $2\pi$; "from the index" evaluates Eq. (27) in 64-bit floats from $n$.*

| Time | float32 accumulator | float64 accumulator | 32-bit integer oscillator | float64 from the index |
|---|---|---|---|---|
| 1.3 s | $8.9 \times 10^{-3}$ | $3.2 \times 10^{-11}$ | $7.1 \times 10^{-5}$ | $3.9 \times 10^{-13}$ |
| 10 s | $7.0 \times 10^{-2}$ | $2.5 \times 10^{-10}$ | $5.7 \times 10^{-4}$ | $4.2 \times 10^{-12}$ |
| 81 s | 0.56 | $2.0 \times 10^{-9}$ | $4.5 \times 10^{-3}$ | $8.8 \times 10^{-11}$ |
| 642 s | lost (wrapped) | $1.6 \times 10^{-8}$ | $3.5 \times 10^{-2}$ | $2.7 \times 10^{-10}$ |
| 1 hour | lost (wrapped) | $8.9 \times 10^{-8}$ | 0.20 | $6.3 \times 10^{-10}$ |
| 1 day | not run | not run | 1.5 | $1.5 \times 10^{-8}$ |

![Figure 33](figures/phase_error_growth.png)

*Figure 33. The errors of Table 22 against time on logarithmic axes, with the bound of Eq. (29) for a 64-bit integer
oscillator meeting the requested frequency. Drawing: `scripts_archive/phase_tracking_checks.py`.*

A 32-bit float accumulator is useless after seconds, and a 32-bit integer oscillator after minutes; a 64-bit float
accumulator would do, but the 64-bit integer oscillator is exact, costs one multiplication and needs no wrapping logic.
When the program also generates the stimulus, it uses the same oscillator on the output's sample count, so stimulus and
reference have exactly the same frequency whatever rounding $D$ carries.

**What the index costs.** The index is not stored with each sample: a sample's index is the first index of its
packet plus its offset in the packet, so the ring carries one 64-bit count per writer and reader and one record per
packet. A record of 32 bytes (first index, device position, time stamp, frame count, flags) adds to the sample data
the fraction

$$
\eta_\mathrm{rec} = \frac{s_\mathrm{rec}}{N_\mathrm{ch}\,b\,N_\mathrm{pkt}}, \tag{30}
$$

with $s_\mathrm{rec}$ the record size, $N_\mathrm{ch}$ channels of $b$ bytes and $N_\mathrm{pkt}$ frames per packet. A
10 ms packet of two 32-bit channels at 192 kHz has $N_\mathrm{pkt} = 1920$, so
$\eta_\mathrm{rec} = 32/(2 \times 4 \times 1920) = 0.21$ %. The atomic counts are touched once per packet by the writer
and twice per block by each reader: with 100 packets per second and three readers that is 700 operations per second,
and even at a pessimistic microsecond each they would take 0.07 % of one core. The position check is one comparison
per packet, and zero-filling happens only at a gap.

The per-sample cost is the reference itself, which any lock-in pays. The script
`scripts_archive/phase_overhead_benchmark.py` timed the mixing core of a lock-in, $I \mathrel{+}= x\cos\varphi$ and
$Q \mathrel{+}= x\sin\varphi$, over 10 s of one 192 kHz channel with five ways of forming $\varphi$, compiled with numba
because no C compiler is installed on this machine; the times are of the order a C loop gives, not a measurement of C.
Table 23 and Figure 34 give two runs.

*Table 23. Per-sample cost of the lock-in mixing core for one channel at 192 kHz, fastest of 7 repetitions, range over
two runs (`research_records/phase_overhead_benchmark_output.txt`). All variants agree with the float64-from-index result
except the table, whose difference is its phase quantisation.*

| Reference | Time per sample | Share of one core at 192 kHz |
|---|---|---|
| None (loop and memory only) | 1.05–1.06 ns | 0.02 % |
| float64 accumulator, `sin` and `cos` | 11.6 ns | 0.22 % |
| 64-bit integer oscillator, `sin` and `cos` | 14.0 ns | 0.27 % |
| float64 from the sample index, `sin` and `cos` | 20.9–21.0 ns | 0.40 % |
| 64-bit integer oscillator, 4096-entry cosine table | 1.06 ns | 0.02 % |

![Figure 34](figures/phase_overhead.png)

*Figure 34. The per-sample times of Table 23; 52 ns per sample would be 1 % of one core at 192 kHz. Drawing:
`scripts_archive/fig_phase_overhead.py`.*

The exact 64-bit oscillator costs 2.4 ns per sample more than the drifting float accumulator, 0.05 % of one core per
channel, and the sine and cosine dominate every variant that computes them. A table costs nothing beyond the loop, but
whether it is precise enough depends on what its errors do to a lock-in.

**How precise a cosine table is.** A table of $2^P$ entries addressed by the top $P$ bits of the oscillator replaces the
phase $\varphi$ by a quantised phase. The difference $e(\varphi)$ is a sawtooth with $2^P$ teeth per cycle and a
peak-to-peak height of $\Delta = 2\pi/2^P$; its fundamental has the amplitude $\Delta/\pi$. Because
$\cos(\varphi + e) \approx \cos\varphi - e\sin\varphi$, that fundamental puts two lines of amplitude $\Delta/(2\pi)$ on
the reference, at the harmonics of order $2^P \pm 1$ of $f_r$, folded into the band. Their level relative to the
reference is

$$
L_\mathrm{spur} = 20\log_{10} 2^{-P} = -6.02\,P\ \mathrm{dB}, \tag{31}
$$

which is $-72.2$ dBc for $P = 12$ and $-96.3$ dBc for $P = 16$, in line with the spurs at least 90 dB down that Analog
Devices shows for 15-bit phase truncation [SW79, Figure 4, p. 4]. Taking the address by truncation instead of rounding
also shifts the phase by half a step on average, $\pi/4096 = 7.7 \times 10^{-4}$ rad for $P = 12$. Linear interpolation
between neighbouring entries leaves an error of at most

$$
|\epsilon| \le \frac{\Delta^2}{8} \tag{32}
$$

for a cosine of unit amplitude, whose second derivative never exceeds 1: $(2\pi/4096)^2/8 = 2.9 \times 10^{-7}$, or
$-130.6$ dB, for $P = 12$. The script `scripts_archive/table_precision_checks.py` checks these figures for 200 reference
frequencies spread over 10 Hz to 20 kHz; Table 24 and Figure 35 give the results. It also confirms where the spurs fall:
for $f_r = 1234.5678$ Hz the two largest error lines lie at 63 555 Hz and 66 024 Hz, the folded harmonics of order 4095
and 4097, within one frequency bin of the prediction.

*Table 24. Precision of cosine tables driven by the 64-bit oscillator, worst case over 200 reference frequencies
between 10 Hz and 20 kHz at 192 kHz, against exact sine and cosine
(`research_records/table_precision_checks_output.txt`). Spur: largest line of the reference's error away from $f_r$.
Bias: amplitude and phase error of the demodulated $I + jQ$ for a full-scale tone at $f_r$. Time: mixing core per
sample, numba standing in for C.*

| Reference | Worst spur | Amplitude bias | Phase bias | Time per sample |
|---|---|---|---|---|
| Table of 4096, truncated address | −72.2 dBc | $1.9 \times 10^{-6}$ | $7.7 \times 10^{-4}$ rad | 1.06 ns |
| Table of 4096, rounded address | −72.2 dBc | $1.9 \times 10^{-6}$ | $9.0 \times 10^{-7}$ rad | 1.43 ns |
| Table of 4096, linear interpolation | −144.5 dBc | $2.0 \times 10^{-7}$ | $1.5 \times 10^{-10}$ rad | 1.96 ns |
| Table of 65 536, rounded address | −96.3 dBc | $1.7 \times 10^{-7}$ | $1.2 \times 10^{-7}$ rad | 1.30 ns |
| Exact `sin` and `cos` | none above the floating-point floor | — | — | 14–18 ns |

![Figure 35](figures/table_spurs.png)

*Figure 35. The largest spur of the reference for each of the 200 frequencies and each table, against the converter's
noise in a 20 kHz band relative to full scale (CS5381, Table 7). Drawing: `scripts_archive/table_precision_checks.py`.*

Two effects follow for a lock-in. The bias of the measured amplitude and phase is negligible once the address is
rounded, $2 \times 10^{-6}$ in amplitude and $10^{-6}$ rad in phase at worst; only the truncated address leaves a phase
offset worth noticing. The spurs matter differently: a lock-in multiplies the input by its reference, so an input
component that falls on a spur frequency appears in the output at the spur level below its own amplitude. With a plain
4096-entry table, a full-scale tone at a spur frequency would read 72 dB below full scale, while the converter's noise
in a 1 Hz bandwidth lies near 160 dB below full scale: 117 dB of dynamic range in 20 kHz (Table 7), lowered by
$10\log_{10}(20\,000) = 43$ dB. The spur frequencies can be computed from $f_r$, but a measurement over a wide dynamic
range should not depend on the input being quiet there. A plain table, rounded, is therefore precise enough for displays
and previews, and not for measurements; these use the 4096-entry table with linear interpolation, at $-144.5$ dBc for
2 ns per sample, or exact sine and cosine for 14–18 ns per sample, both well under 0.5 % of one core.

**Output and input share a clock but not a start.** Capture and playback are two WASAPI streams (Table 1). On one
device they run from the same sample clock, so the offset between the stimulus's index and the input's index is
constant while both run, but it changes with every start, and a playback underrun shifts it. The playback clock's
position, read with `IAudioClock::GetPosition` in units given by `IAudioClock::GetFrequency` [M9; M16], lets the engine
compare the frames it has written with those played and detect such a slip. The robust way, as for transfer functions
(Section 11.1), is to record the stimulus on the second input and take the reference phase from that channel: offsets
and underruns then drop out, at the cost of one input. Both inputs of a converter share its sample clock; any fixed
delay between its two channels is measured once with the same signal on both. An external reference, such as a
chopper's, goes to the second input in the same way, and the engine recovers its phase sample by sample by quadrature
demodulation or a software phase-locked loop, in place of the oscillator.

## 14. Open questions

- Visual Analyser 27: the maximum sample rate and bit depth of each engine, and whether the generator path is 16-bit,
  are not stated.
- ARTA 1.9.8: no change list against 1.9.7 exists, and the implementation language is not stated.
- Daqarta: the assembly-language implementation rests on the author's Usenet posts, which do not name the program.
- REW: the exact deconvolution and its regularisation, and the `.mdat` layout, are not documented.
- Theremino MCA 7.4: only the 2013 code of version 6.2 is readable online; whether 7.4 adds 24-bit or stereo capture,
  gap detection or live time needs the 24.5 MB source archive, which was not downloaded. Which licence the authors
  intend is unclear.
- PRA: language, audio interface and algorithm are not public.
- RogaREC: licence, language and audio interface are not stated.
- How reliably drivers raise WASAPI's discontinuity flag and ASIO's overload report is not documented; miniaudio's
  source notes systems that set the discontinuity flag on every packet [L5].
- The licence basis of the ASIO library bundled with python-sounddevice is not stated.
- The gain drift and warm-up of the Scarlett and Topping interfaces: neither maker publishes them, and the only measured
  interfaces, the E-MU 0404 and ESI UGM96 at about ±300 ppm/°C (Section 12.8), are older designs with potentiometer or
  fixed gain; their warm-up was not measured. Test 5 of Section 12.10 gives both for a given unit.
- The Topping E2x2's converter: the AK4621 is named by a review and a forum post but not shown in a photograph; which of
  its two filters Topping uses, and whether the DC-removal high-pass is on, are unknown. The converters of the other
  Scarlett 4th-generation models are unknown.
- The noise spectra above 20 kHz were measured in loopback, with the output converter included; the input converter
  alone is at most that noisy.
- Whether an interface's firmware applies a digital predistortion of the kind ESS converters offer for their own
  distortion compensation is not documented.
- The Amptek detector data sheets were read from Internet Archive copies, because amptek.com refused automated requests;
  their PDF dates are given in `research_records/detectors_findings.md`.
- The benchmarks of Sections 13.2 and 13.5 ran on one machine that was in other use. They time each operation alone,
  so the concurrent load of Eq. (19) is a sum, not a measurement, and the drawing was timed offscreen with Qt's
  software raster; on-screen drawing, with or without PyQtGraph's OpenGL option, is not measured.
- Whether any browser ships the dropped-frame counters of the Media Capture Extensions draft [SW5] was not checked.
- The plotting speed of the Python web-interface frameworks of Table 14, and a browser's decoding and drawing of
  binary frames, are not measured; `scripts_archive/browser_draw_benchmark.py` measures the latter when its page is
  open in a visible browser window. pywebview's window was not tried.
- The browser's texture upload and shader time for spectrograms and colour-graded displays (Section 13.10) are not
  measured, and the compression ratio of density snapshots was taken from one synthetic image; real maps compress
  differently.
- The WebAssembly kernel of Section 13.11 ran in Node.js, not in a browser, without SIMD, and was written by hand;
  compiled modules, SIMD, and the speed of the Wasmtime and Wasmer runtimes are not measured.
- No engine has been prototyped. The thread layout of Figure 31 and the ring of Figure 32 are designs, not tested
  programs; the fixed delay between the two inputs of each interface, which the reference-channel method of
  Section 13.13 corrects, is not measured; and the wasapi crate's packet flags, frame index and timestamp
  (Section 13.12) are read from its documentation only.
- The native capture of Sections 13.6 and 13.7 does not exist yet. How often real drivers in exclusive mode raise the
  discontinuity flag, whether they grant a long buffer outside the event-driven mode, the round-trip latency of the two
  interfaces, and whether the Topping, whose maker supplies only an ASIO driver, is served by Windows' USB Audio 2.0
  class driver [M17] are open.

## References

Web pages were read on 7 December 2026; local copies are in `sources/`.

**Microsoft documentation**

- [M1] Exclusive-Mode Streams (updated 17 Jul 2026). https://learn.microsoft.com/en-us/windows/win32/coreaudio/exclusive-mode-streams
- [M2] Device Formats. https://learn.microsoft.com/en-us/windows/win32/coreaudio/device-formats
- [M3] Core Audio APIs. https://learn.microsoft.com/en-us/windows/win32/coreaudio/core-audio-apis-in-windows-vista
- [M4] User-Mode Audio Components. https://learn.microsoft.com/en-us/windows/win32/coreaudio/user-mode-audio-components
- [M5] AUDCLNT_STREAMOPTIONS enumeration. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/ne-audioclient-audclnt_streamoptions
- [M6] Audio Signal Processing Modes. https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/audio-signal-processing-modes
- [M7] IAudioCaptureClient::GetBuffer. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudiocaptureclient-getbuffer
- [M8] _AUDCLNT_BUFFERFLAGS enumeration. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/ne-audioclient-_audclnt_bufferflags
- [M9] IAudioClock::GetPosition. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclock-getposition
- [M10] Low Latency Audio. https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/low-latency-audio
- [M11] Waveform Audio. https://learn.microsoft.com/en-us/windows/win32/multimedia/waveform-audio
- [M12] IAudioClient::Initialize. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-initialize
- [M13] Kernel Streaming. https://learn.microsoft.com/en-us/windows-hardware/drivers/stream/kernel-streaming
- [M14] waveInGetPosition. https://learn.microsoft.com/en-us/windows/win32/api/mmeapi/nf-mmeapi-waveingetposition
- [M15] IAudioClient::GetStreamLatency. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclient-getstreamlatency
- [M16] IAudioClock::GetFrequency. https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudioclock-getfrequency
- [M17] USB Audio 2.0 drivers (`usbaudio2.sys`, shipped with Windows since Windows 10 version 1703; a maker's driver is preferred when installed). https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/usb-2-0-audio-drivers (copy in `sources/software_stack/build_tools/`)

**Apple and Linux**

- [AP1] Apple Technical Note TN2091, Device input using the HAL Output Audio Unit. https://developer.apple.com/library/archive/technotes/tn2091/_index.html
- [AL1] ALSA library, PCM (digital audio) plugins. https://www.alsa-project.org/alsa-doc/alsa-lib/pcm_plugins.html
- [AL2] ALSA library, PCM (digital audio) interface: states, the `-EPIPE` xrun code, timestamps. https://www.alsa-project.org/alsa-doc/alsa-lib/pcm.html (copy in `sources/stack/linux/`)

**Steinberg ASIO**

- [S1] Steinberg press release, New ASIO open-source license paves way for OBS partnership, 15 Oct 2025. https://ocl-steinberg-live.steinberg.net/_storage/asset/808575/storage/master/Press%20Release%20-%202025-10-15%20-%20OBS%20Partnership-%20EN.pdf
- [S2] Steinberg, ASIO SDK, open-source licence variant. https://www.steinberg.net/developers/asiosdk-open/
- [S3] Steinberg, proprietary SDK page. https://www.steinberg.net/developers/prorietary-sdk/
- [S4] Steinberg forum, ASIO SDK Proprietary Licensing FAQ, posted 21 Oct 2026. https://forums.steinberg.net/t/asio-sdk-proprietary-licensing-faq/1044024
- [S5] Steinberg ASIO SDK 2.3.4 (15 Oct 2025): documentation "Steinberg ASIO SDK 2.3" (50 pp.), licence file, change log and usage guidelines, read from the copy at https://github.com/jcelerier/asio-2 (the SDK itself is at https://www.steinberg.net/asiosdk).
- [S6] Steinberg ASIO SDK Licensing Agreement 2.0.5 (version 2.3.4, 15 Oct 2025). https://download.steinberg.net/sdk_downloads/Steinberg%20ASIO%20Licensing%20Agreement.pdf

**Visual Analyser**

- [V1] Download page with the licence box (27.06). https://www.sillanumsoft.org/en/download.html
- [V2] Visual Analyser EULA, "Version 2026 - Draft". https://www.sillanumsoft.org/assets/docs/FreeLicense.pdf
- [V3] Sound cards page (MME, WASAPI and ASIO). https://www.sillanumsoft.org/en/sound-cards.html
- [V4] History page. https://www.sillanumsoft.org/en/history.html
- [V5] About page. https://www.sillanumsoft.org/en/about.html
- [V6] Acknowledgements page. https://www.sillanumsoft.org/en/acknowledgements.html
- [V7] Feature pages: https://www.sillanumsoft.org/en/spectrum.html, /distortion.html, /frequency-response.html, /zrlc.html, /uncertainty.html
- [V8] A. Accattatis, M. Salmeri, A. Mencattini, G. Rabottino, R. Lojacono, "Visual Analyser: a sophisticated virtual measurements laboratory for students", 16th IMEKO TC4 Symposium, Florence, 2008, paper IMEKO-TC4-2008-073. https://www.imeko.info/publications/tc4-2008/IMEKO-TC4-2008-073.pdf
- [V9] A. Accattatis, G. Saggio, F. Giannini, "A real time FFT-based impedance meter with bias compensation", Measurement 44, 702–707 (2011). https://doi.org/10.1016/j.measurement.2011.01.008
- [V10] A. Accattatis, Strumentazione virtuale per la misura di grandezze elettriche e calcolo dell'incertezza, PhD thesis, Università di Roma Tor Vergata (2010). https://www.sillanumsoft.org/assets/docs/phd-thesis.pdf
- [V11] A. Accattatis, Sviluppo di uno strumento virtuale real-time per la generazione, analisi e acquisizione di segnali, undergraduate thesis, Università di Roma Tor Vergata (2006). https://www.sillanumsoft.org/legacy/Download/ThesisVA.pdf
- [V12] Legacy change log (versions 8.10 to 25). https://www.sillanumsoft.org/legacy/news.htm
- [V13] Older one-page licence. https://www.sillanumsoft.org/legacy/Download/VisualAnalyserLicense.pdf

**ARTA, STEPS and LIMP**

- [A1] ARTALABS home page. https://www.artalabs.hr/index.htm
- [A2] Download page. https://www.artalabs.hr/download.htm
- [A3] News page (version history 2006–2024). https://www.artalabs.hr/news.htm
- [A4] FAQ. https://www.artalabs.hr/faqs.htm
- [A5] I. Mateljan, ARTA User Manual, version 1.9.8 (December 2024). https://www.artalabs.hr/download/ARTA-user-manual.pdf
- [A6] I. Mateljan, STEPS User Manual, version 1.9.8. https://www.artalabs.hr/download/STEPS-user-manual.pdf
- [A7] I. Mateljan, LIMP User Manual, version 1.9.8. https://www.artalabs.hr/download/LIMP-user-manual.pdf
- [A8] I. Mateljan, K. Ugrinović, "The comparison of room impulse response measuring systems", 1st Alps-Adria Acoustics Association Congress, Portorož (2003). https://www.artalabs.hr/papers/im-aaaa2003.pdf
- [A9] I. Mateljan, "Signal selection for the room acoustics measurement", Proc. 1999 IEEE WASPAA, pp. 199–202. https://doi.org/10.1109/ASPAA.1999.810884
- [A10] ARTALABS download page as archived on 30 Mar 2012 (prices and demo mode). http://web.archive.org/web/20120330021713/http://www.artalabs.hr:80/download.htm
- [A11] F. Reimann, Application note AN8, repetitive measurements with the script language AutoIt (2011). https://www.artalabs.hr/AppNotes/AN8-Repetitive%20measurements%20with%20script%20language%20AutoIT%20EngRev1.pdf

**Daqarta**

- [D1] Home page (12.0.0). https://www.daqarta.com/
- [D2] Help topic "Trial Period And Beyond". https://www.daqarta.com/dw_ii22.htm
- [D3] End-user licence agreement. https://www.daqarta.com/dw_ii33.htm
- [D4] Revision history, 12.0.0. https://www.daqarta.com/dw_0rrr.htm
- [D5] Revision history, 5.00. https://www.daqarta.com/dw_0r77.htm
- [D6] Duplex delay. https://www.daqarta.com/dw_0udd.htm
- [D7] Sample rate. https://www.daqarta.com/dw_0xrr.htm and https://www.daqarta.com/dw_0xaa.htm
- [D8] Generator output bits. https://www.daqarta.com/dw_0gbb.htm
- [D9] THD meter. https://www.daqarta.com/dw_0d0t.htm
- [D10] Remote control: https://www.daqarta.com/dw_ooxx.htm, https://www.daqarta.com/dw_oo0k.htm, DqaCmd https://www.daqarta.com/dw_oo0e.htm
- [D11] Amplitude histogram. https://www.daqarta.com/dw_0vhh.htm
- [D12] B. Masta, posts in comp.lang.asm.x86: "SEH on Wow64 (Vista)", Aug–Sep 2009, https://groups.google.com/g/comp.lang.asm.x86/c/UImAxvq3XGI; "Pointer to struct? (TASM)", 28 Jun 2011, https://groups.google.com/g/comp.lang.asm.x86/c/7JGmTzFlhKA
- [D13] Input and output synchronisation. https://www.daqarta.com/dw_0u0d.htm
- [D14] Macro overview. https://www.daqarta.com/dw_oooo.htm

**Room EQ Wizard**

- [R1] Home page (release 5.31.3). https://www.roomeqwizard.com/
- [R2] Pro upgrade page. https://www.roomeqwizard.com/upgrades.html
- [R3] End-user licence agreement. https://www.roomeqwizard.com/eula.html
- [R4] Beta release notes (to 5.40 beta 155, 6 Dec 2026). https://www.roomeqwizard.com/beta.html
- [R5] Revision history (to 5.31.3). https://www.roomeqwizard.com/changehistory.html
- [R6] Help, welcome page (5.40 beta). https://www.roomeqwizard.com/betahelp/help/html/welcome.html
- [R7] Help, soundcard pages. https://www.roomeqwizard.com/betahelp/help/html/soundcard.html and https://www.roomeqwizard.com/betahelp/help/html/calsoundcard.html
- [R8] Help, making measurements and analysis preferences. https://www.roomeqwizard.com/betahelp/help/html/makingmeasurements.html and https://www.roomeqwizard.com/betahelp/help/html/analysis.html
- [R9] Help, REW API. https://www.roomeqwizard.com/betahelp/help/html/api.html
- [R10] Help, RTA and spectrum. https://www.roomeqwizard.com/betahelp/help/html/spectrum.html
- [R11] J. Mulcahy, "Room EQ Wizard: what is it, how did it come to be and where is it going?", AES Melbourne, 8 Aug 2022 (slides). https://www.aesmelbourne.org.au/wp-content/media/AESMelb_REW_August2022.pdf
- [R12] OpenJDK 17, Java Sound on Windows, `PLATFORM_API_WinOS_DirectSound.cpp`. https://github.com/openjdk/jdk17u/blob/master/src/java.desktop/windows/native/libjsound/PLATFORM_API_WinOS_DirectSound.cpp
- [R13] Help, impedance measurement. https://www.roomeqwizard.com/betahelp/help/html/impedancemeasurement.html

**Theremino MCA and other sound-card MCAs**

- [T1] Theremino, radioactivity downloads (Theremino MCA 7.4). https://www.theremino.com/downloads/radioactivity
- [T2] Theremino, copyrights page. https://www.theremino.com/contacts/copyrights
- [T3] Theremino MCA 6.2 source snapshot (8 Dec 2013). http://pico.dreamhosters.com/soft/snapshot/Sources/
- [T4] Theremino MCA Help V6 (21 Nov 2013). http://pico.dreamhosters.com/soft/ThereminoMCA_Help_ENG.pdf
- [T5] Theremino, Signal Conditioning V4.3 (16 Feb 2013). http://pico.dreamhosters.com/soft/SignalConditioning_ENG.pdf
- [T6] Theremino, Minimizing FWHM (13 Oct 2013). http://pico.dreamhosters.com/soft/MinimizingFWHM_ENG.pdf
- [T7] Theremino, PMT Adapters V3.3 (5 Mar 2013). http://pico.dreamhosters.com/soft/PmtAdapters_ENG.pdf
- [T8] Theremino blog, gamma spectrometry, with comments 2020–2026. https://www.theremino.com/blog/gamma-spectrometry
- [T9] Gammaspectacular GS-PRO-V5 brochure (October 2023). https://www.gammaspectacular.com/download/pdf_brochures/GS-PRO-V5_Broshure.pdf
- [T10] Theremino, test audio files. https://www.theremino.com/blog/gamma-spectrometry/audio-files
- [T11] BecqMoni, active fork. https://github.com/Am6er/BecqMoni
- [T12] ImpulseQt. https://github.com/ssesselmann/ImpulseQt
- [T13] PRA. https://www.gammaspectacular.com/marek/pra/index.html
- [T14] GammaLab. https://github.com/ipelupessy/gammalab

**ROGA Instruments**

- [G1] FFT spectrum analyzer freeware page, https://roga-instruments.com/fft-spectrum-analyzer-freeware/, with the Internet Archive captures listed at http://web.archive.org/cdx/search/cdx?url=roga-instruments.com/fft-spectrum-analyzer-freeware*
- [G2] DAQ software freeware page. https://roga-instruments.com/free-measurement-data-acquisition-software/
- [G3] NVH Analyzer Pro datasheet (PDF created 28 Feb 2024). https://roga-instruments.com/downloads/PDF/NVH_Analyzer_Pro-EN.pdf
- [G4] NVH Analyzer FAQ. https://roga-instruments.com/nvh-analyzer-faq/
- [G5] RogaDAQ 384. https://roga-instruments.com/usb-daq-card-384-khz-32bit-24bit-adc-iepe-daq-120-khz/
- [G6] RogaDAQ2. https://roga-instruments.com/rogadaq2/
- [G7] Price list. https://roga-instruments.com/roga-mrsp-price-list/

**Other programs and method code**

- [O1] Friture. https://github.com/tlecomte/friture
- [O2] Open Sound Meter. https://github.com/psmokotnin/osm
- [O3] Audacity, repository and ASIO manual page. https://github.com/audacity/audacity and https://manual.audacityteam.org/man/asio_audio_interface.html
- [O4] HiFiScan. https://github.com/erdewit/HiFiScan
- [O5] MATAA. https://github.com/mbrennwa/mataa
- [O6] QuantAsylum QA40x, PyQa40x and QA40xPlot. https://github.com/QuantAsylum/QA40x, https://github.com/QuantAsylum/PyQa40x, https://github.com/MZachmann/QA40xPlot
- [O7] Soundcard Oscilloscope (archived page). https://web.archive.org/web/20240625225337/https://www.zeitnitz.eu/scms/scope_en?mid=4.01
- [O8] Spectrum Lab. https://www.qsl.net/dl4yhf/spectra1.html
- [O9] RightMark Audio Analyzer. http://audio.rightmark.org/products/rmaa.shtml; Multi-Instrument, https://www.virtins.com/multi-instrument.shtml; SpectraPLUS-SC, https://www.spectraplus.com/; Smaart, https://www.rationalacoustics.com/collections/smaart
- [O10] pyfar. https://github.com/pyfar/pyfar
- [O11] SciPy. https://github.com/scipy/scipy
- [O12] endolith, waveform_analysis. https://github.com/endolith/waveform_analysis

**Libraries and universal ASIO drivers**

- [L1] PortAudio. https://github.com/PortAudio/portaudio
- [L2] python-sounddevice. https://github.com/spatialaudio/python-sounddevice
- [L3] RtAudio. https://github.com/thestk/rtaudio
- [L4] JUCE. https://github.com/juce-framework/JUCE
- [L5] miniaudio. https://github.com/mackron/miniaudio
- [L6] NAudio. https://github.com/naudio/NAudio
- [L7] cpal. https://github.com/RustAudio/cpal
- [L8] ASIO4ALL. https://www.asio4all.org/
- [L9] FlexASIO. https://github.com/dechamps/FlexASIO
- [L10] JAsioHost. https://github.com/mhroth/jasiohost
- [L11] csjsound-provider. https://github.com/pavhofman/csjsound-provider

**Pulse processing**

- [P1] V. T. Jordanov, G. F. Knoll, "Digital synthesis of pulse shapes in real time for high resolution radiation spectroscopy", Nucl. Instrum. Methods A 345, 337–345 (1994). https://doi.org/10.1016/0168-9002(94)91011-1

**Audio interfaces as digitizers**

- [IF1] Focusrite, Scarlett 2i2 4th Gen user guide, version 4.0 (13 Jun 2024), specifications p. 43. https://fael-downloads-prod.focusrite.com/customer/prod/downloads/scarlett_2i2_4th_gen_user_guide_v4-pdf-en.pdf
- [IF2] Topping, E2x2 user manual V1.6 and E2x2 OTG manual V1.3 (Sept 2025), specifications p. 6. https://download.topping.pro/downloads/
- [IF3] Cirrus Logic, CS5381 data sheet DS563F3 (Oct 2021), pp. 6–7. https://statics.cirrus.com/pubs/proDatasheet/CS5381_F3.pdf
- [IF4] Asahi Kasei Microdevices, AK4621 data sheet MS1258-E-02 (Sept 2017), pp. 7, 9–11. https://www.akm.com/content/dam/documents/products/audio/audio-codec/ak4621ef/ak4621ef-en-datasheet.pdf
- [IF5] Audio Science Review, Focusrite Scarlett 2i2 4th Gen interface review (26 Nov 2024). https://www.audiosciencereview.com/forum/index.php?threads/focusrite-scarlett-2i2-4th-gen-interface-review.58790/
- [IF6] Audio Science Review, Topping E2x2 audio interface review (31 Oct 2023). https://www.audiosciencereview.com/forum/index.php?threads/topping-e2x2-audio-interface-review.49127/
- [IF7] AV Watch, Scarlett 2i2 4th Gen measurements with RMAA (24 Mar 2025). https://av.watch.impress.co.jp/docs/series/dal/1672230.html
- [IF8] AV Watch, Topping E2x2 OTG measurements with RMAA (26 May 2025). https://av.watch.impress.co.jp/docs/series/dal/2016963.html
- [IF9] Soundref, Focusrite Scarlett 2i2 4th Gen review, with board photographs (Jan 2024). https://soundref.com/focusrite-scarlett-2i2-4th-gen-review/
- [IF10] Amptek, PX5 digital pulse processor: product page and data sheet (copy in `sources/mca/`), specifications p. 2. https://amptek.com/products/digital-pulse-processors/px5-digital-pulse-processor
- [IF11] Amptek, DP5 digital pulse processor and MCA, product page. https://www.amptek.com/products/digital-pulse-processors/dp5-digital-pulse-processor-and-mca
- [IF12] Focusrite, Scarlett 4i4 4th Gen user guide, version 2.0 (13 Jun 2024), specifications p. 47. https://fael-downloads-prod.focusrite.com/customer/prod/downloads/scarlett_4i4_4th_gen_user_guide_v2-pdf-en.pdf
- [IF13] Focusrite, Scarlett 16i16 4th Gen user guide, version 3.1, specifications p. 52. https://fael-downloads-prod.focusrite.com/customer/prod/downloads/scarlett_16i16_4th_gen_user_guide_v3_en.pdf

**Detectors** (copies in `sources/detectors/`; Amptek documents from Internet Archive copies of amptek.com)

- [DT1] Luxium Solutions, LaBr₃(Ce) performance summary, Table 1, p. 5.
- [DT2] Luxium Solutions, NaI(Tl) scintillation material data sheet (04-23).
- [DT3] R. Hawrami, A. Farsoni, H. Sabet, D. Szydel et al., "Growth and evaluation of improved CsI:Tl and NaI:Tl scintillators", arXiv:2106.10403, pp. 1–5. https://arxiv.org/abs/2106.10403
- [DT4] Hellma/Scionix, SCINT2017 poster 211 on CeBr₃ and NaI(Tl) detectors (21 Sept 2017), Tables 1–2.
- [DT5] Saint-Gobain Crystals, BGO data sheet (06-18), p. 2.
- [DT6] Kromek, GR1 gamma-ray spectrometer brochure SPF-DOC-1208 Rev16 (9 Jan 2023), p. 7.
- [DT7] SiPM data sheets: Hamamatsu S13360 (KAPD1052E07, Jul 2025, p. 3) and S14160 (KAPD1064E04, Nov 2024, p. 2); onsemi MICROJ-SERIES/D Rev 9 (pp. 1–2) and MICROC-SERIES/D Rev 9 (p. 4); Broadcom AFBR-S4N44C013 DS103 (p. 4).
- [DT8] F. Salathe, T. Kihm, "Optimized digital filtering techniques for radiation detection with HPGe detectors", Nucl. Instrum. Methods A 808, 150–155 (2016), Fig. 5. https://doi.org/10.1016/j.nima.2015.11.051
- [DT9] Amptek, XR-100CR Si-PIN detector specifications (2011), pp. 1–2.
- [DT10] Amptek, detector selection guide B2 (2022), p. 4.
- [DT11] Amptek, XR-100SDD specifications (2013), Figs. 2–4 and p. 2.
- [DT12] Amptek, FAST SDD 25 mm² specifications (2017), pp. 2–3.
- [DT13] G. Bertuccio et al., "X-ray silicon drift detector–CMOS front-end system with high energy resolution at room temperature", IEEE Trans. Nucl. Sci. 63, 400–406 (2016), Table II and Fig. 10. https://doi.org/10.1109/TNS.2015.2513602
- [DT14] Amptek, XR-100T-CdTe user manual B2 (2018), pp. 6 and 10.
- [DT15] Amptek, XR-100T-CdTe data sheet (May 2006), p. 1.
- [DT16] Luxium Solutions, LaBr₃:Ce and LaBr₃:Ce,Sr data sheet (04-23), p. 1.
- [DT17] Hamamatsu Photonics, Photomultiplier Tubes: Basics and Applications, 4th ed., §13.1.1, p. 246.
- [DT18] Luxium Solutions, scintillation products brochure (2024), property table p. 5.
- [DT19] B. K. Wuenschek, Y. Fujiwara, T. Hashimoto, R. S. Hayano, M. Iio et al., "Temperature dependencies of the energy and time resolution of silicon drift detectors", arXiv:1103.2254, p. 10 and Fig. 6. https://arxiv.org/abs/1103.2254
- [DT20] S. Wen, R. Zhou, "Temperature peak-drift correction method for NaI(Tl) detectors using the background peak", Sensors 24, 2621 (2024), Table 2. https://doi.org/10.3390/s24082621

**Gain stability** (copies in `sources/gain_stability/`)

- [GS1] Cirrus Logic, CS5361 data sheet DS467F2, p. 5. https://statics.cirrus.com/pubs/proDatasheet/CS5361_F2.pdf
- [GS2] Texas Instruments, PCM1840 data sheet SBAS989 (Apr 2019), p. 5. https://www.ti.com/lit/ds/symlink/pcm1840.pdf
- [GS3] THAT Corporation, 6261/6263/6266 data sheet, document 600190 Rev 05 (2018), pp. 2–3. https://thatcorp.com/datashts/THAT_626x_Datasheet.pdf
- [GS4] GBS Elektronik, MCA166-USB application note "Behavior at different temperatures". https://www.manualsdir.com/manuals/770094/gbs-elektronik-mca166-usb-behavior-at-different-temperatures.html
- [GS5] Mirion Technologies, Osprey specification sheet SPC-257 rev B, pp. 2–3.
- [GS6] Ortec, DSPEC 50/502 brochure, p. 6 (distributor copy).
- [GS7] S. Beguš, F. Policardi, J. Drnovšek, "Časovna stabilnost občutljivosti zvočne kartice v akustičnih merilnih sistemih" (Time stability of sound card sensitivity in acoustic measurement systems), ERK'2014, Portorož, vol. A, pp. 269–272. The original address https://erk.fe.uni-lj.si/2014/begus(casovna)p.pdf returns 404; read from the Internet Archive copy of 9 May 2021, http://web.archive.org/web/20210509190121/https://erk.fe.uni-lj.si/2014/begus(casovna)p.pdf (copy in `sources/gain_stability/`).
- [GS8] Gammaspectacular forum, "Spectrum shifts to the left between run" (Sept 2024). https://www.gammaspectacular.com/phpBB3/viewtopic.php?p=6000
- [GS9] R. A. Dudley, R. Scarpatetti, "Stabilization of a gamma scintillation spectrometer against zero and gain drifts", Nucl. Instrum. Methods 25, 297–313 (1963). https://doi.org/10.1016/0029-554X(63)90201-5
- [GS10] QuantAsylum, QA403 product sheet Rev H (Feb 2022), p. 2.
- [GS11] R. Tavčar, J. Bojkovski, S. Beguš, "Sound-card-based Johnson noise thermometer", Measurement 225, 114077 (2024). https://doi.org/10.1016/j.measurement.2023.114077

**Software stacks** (copies in `sources/software_stack/`)

- [SW1] WHATWG, WebUSB API, "Protected interface classes" table (the specification moved from the WICG address). https://usb.spec.whatwg.org/
- [SW2] WICG, Unrestricted WebUSB explainer (`usb-unrestricted` for Isolated Web Apps). https://github.com/WICG/webusb/blob/main/unrestricted-usb-explainer.md
- [SW3] W3C, Web Audio API, editor's draft: `MediaStreamAudioSourceNode` (resampling to the context's rate) and `AudioContextOptions.renderSizeHint` (render quantum of 128 frames by default). https://webaudio.github.io/web-audio-api/
- [SW4] W3C, Media Capture and Streams, editor's draft: `MediaTrackSupportedConstraints` (`echoCancellation`, `autoGainControl`, `noiseSuppression`, `sampleRate`). https://w3c.github.io/mediacapture-main/
- [SW5] W3C, Media Capture and Streams Extensions, editor's draft: `MediaStreamTrackAudioStats`, delivered and dropped audio frames ("lack Working Group consensus"). https://w3c.github.io/mediacapture-extensions/
- [SW6] Chromium source, `media/audio/win/audio_low_latency_input_win.cc` (main branch): `IAudioClient::Initialize` with `AUDCLNT_SHAREMODE_SHARED`, `DCHECK_LE(params.channels(), 2)`, glitch accounting from the device position. https://chromium.googlesource.com/chromium/src/+/refs/heads/main/media/audio/win/audio_low_latency_input_win.cc
- [SW7] Qt 6 documentation, Qt Licensing (commercial, LGPLv3 or GPLv3). https://doc.qt.io/qt-6/licensing.html; read from an Internet Archive copy, because doc.qt.io refused automated requests.
- [SW8] Qt 6 documentation, QStyleFactory (platform styles `windows11` and `windowsvista`), and What's New in Qt 6.7 ("Added Windows 11 style", the default on Windows 11). https://doc.qt.io/qt-6/qstylefactory.html, https://doc.qt.io/qt-6/whatsnew67.html; Internet Archive copies.
- [SW9] Qt for Python, Licenses Used in Qt for Python (LGPL or the Qt commercial licence). https://doc.qt.io/qtforpython-6/licenses.html; Internet Archive copy.
- [SW10] PyQtGraph, licence (MIT). https://github.com/pyqtgraph/pyqtgraph/blob/master/LICENSE.txt
- [SW11] NumPy and SciPy licences (BSD-3-Clause); numba licence (BSD-2-Clause). https://github.com/numpy/numpy/blob/main/LICENSE.txt, https://github.com/scipy/scipy/blob/main/LICENSE.txt, https://github.com/numba/numba/blob/main/LICENSE
- [SW12] python-rtmixer, README ("The audio callback is implemented in C … and doesn't invoke the Python interpreter"). https://github.com/spatialaudio/python-rtmixer
- [SW13] T. Wouters, M. Page, S. Gross, PEP 779, Criteria for supported status for free-threaded Python (Python 3.14; resolution 16 Jun 2025). https://peps.python.org/pep-0779/
- [SW14] Microsoft, Desktop Guide (Windows Forms .NET): "a UI framework for building Windows desktop apps". https://learn.microsoft.com/en-us/dotnet/desktop/winforms/overview/
- [SW15] Licences of the C++ and C# parts: FFTW (GPL version 2 or later; a commercial licence is offered), https://www.fftw.org/doc/License-and-Copyright.html; pocketfft (BSD-3-Clause), https://github.com/mreineck/pocketfft; QCustomPlot (GPL by default, commercial on request), https://www.qcustomplot.com/index.php/licensing; Math.NET Numerics (MIT), https://github.com/mathnet/mathnet-numerics; FftSharp (MIT), https://github.com/swharden/FftSharp; ScottPlot (MIT), https://github.com/ScottPlot/ScottPlot; Avalonia (MIT), https://github.com/AvaloniaUI/Avalonia.
- [SW16] Avalonia documentation, Welcome: "Avalonia's own rendering engine … No native control wrappers". https://docs.avaloniaui.net/docs/welcome
- [SW17] Licences of the binding, server and browser-plot parts: nanobind and pybind11 (BSD-3-Clause), https://github.com/wjakob/nanobind, https://github.com/pybind/pybind11; FastAPI (MIT), https://github.com/fastapi/fastapi; uPlot (MIT), https://github.com/leeoniya/uPlot.
- [SW18] Python documentation, `gc` module: `gc.freeze()` moves all tracked objects to a permanent generation that later collections ignore. https://docs.python.org/3/library/gc.html
- [SW19] Python documentation, What's New in Python 3.14, "Garbage collection": the incremental collector of 3.14.0–3.14.4 was reverted to the generational collector of 3.13 in 3.14.5. https://docs.python.org/3/whatsnew/3.14.html
- [SW20] Python documentation, What's New in Python 3.11, `time`: on Windows 8.1 and newer `time.sleep()` uses a high-resolution waitable timer. https://docs.python.org/3/whatsnew/3.11.html
- [SW21] Python documentation, `multiprocessing.shared_memory`. https://docs.python.org/3/library/multiprocessing.shared_memory.html
- [SW22] Riverbank Computing, PyQt ("dual licensed … under the GNU GPL v3 and the Riverbank Commercial License. Unlike Qt, PyQt is not available under the LGPL") and its License FAQ. https://www.riverbankcomputing.com/software/pyqt/, https://www.riverbankcomputing.com/commercial/license-faq
- [SW23] J. Nielsen, "Response Times: The 3 Important Limits", Nielsen Norman Group (excerpt from Usability Engineering, 1993): 0.1 s as the limit for an instantaneous feel. https://www.nngroup.com/articles/response-times-3-important-limits/
- [SW24] Licences of parts for a native engine: Boost.Beast (Boost Software License 1.0), https://github.com/boostorg/beast; IXWebSocket (BSD-3-Clause), https://github.com/machinezone/IXWebSocket; libzmq (MPL-2.0), https://github.com/zeromq/libzmq; pyzmq (BSD-3-Clause), https://github.com/zeromq/pyzmq.
- [SW25] I. Fette, A. Melnikov, RFC 6455, The WebSocket Protocol (2011), §10.2 Origin Considerations. https://www.rfc-editor.org/rfc/rfc6455
- [SW26] OWASP Cheat Sheet Series, WebSocket Security Cheat Sheet (cross-site WebSocket hijacking, origin validation, authentication). https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html
- [SW27] C. Thompson, "New permission prompt for Local Network Access", Chrome for Developers (9 Jun 2025, updated 29 Sep 2025: launching in Chrome 142). https://developer.chrome.com/blog/local-network-access
- [SW28] MDN, Secure contexts (potentially trustworthy origins: https, wss, file, loopback addresses and localhost). https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts
- [SW29] MDN, Features restricted to secure contexts. https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts/features_restricted_to_secure_contexts
- [SW30] MDN, Window: showSaveFilePicker() method (limited availability, experimental, secure context only). https://developer.mozilla.org/en-US/docs/Web/API/Window/showSaveFilePicker
- [SW31] J. Archibald, "Heavy throttling of chained JS timers beginning in Chrome 88", Chrome for Developers. https://developer.chrome.com/blog/timer-throttling-in-chrome-88
- [SW32] MDN, Window: requestAnimationFrame() method (paused in background tabs in most browsers). https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame
- [SW33] Chrome for Developers, Page Lifecycle API (hidden, frozen and discarded states). https://developer.chrome.com/docs/web-platform/page-lifecycle-api
- [SW34] Tauri, Webview Versions (WebView2 on Windows, WebKit on macOS and Linux). https://v2.tauri.app/reference/webview-versions/
- [SW35] Bokeh documentation, Data sources (`ColumnDataSource.stream`) and Bokeh server applications (`add_periodic_callback`); licence BSD-3-Clause. https://docs.bokeh.org/en/latest/docs/user_guide/basic/data.html, https://docs.bokeh.org/en/latest/docs/user_guide/server/app.html, https://github.com/bokeh/bokeh
- [SW36] Panel documentation, periodic callbacks (`pn.state.add_periodic_callback`); licence BSD-3-Clause. https://panel.holoviz.org/how_to/callbacks/periodic.html, https://github.com/holoviz/panel
- [SW37] NiceGUI, README (FastAPI back end, Vue and Quasar front end, WebSocket kept open after the page loads, timer "even every 10 ms"); licence MIT. https://github.com/zauberzeug/nicegui
- [SW38] Dash documentation, Live Updating Components (`dcc.Interval`; WebSocket callbacks with a FastAPI or Quart back end); licence MIT. https://dash.plotly.com/live-updates, https://github.com/plotly/dash
- [SW39] Streamlit documentation, Main concepts (the script reruns from top to bottom) and Fragments (`run_every`); licence Apache-2.0. https://docs.streamlit.io/get-started/fundamentals/main-concepts, https://docs.streamlit.io/develop/concepts/architecture/fragments, https://github.com/streamlit/streamlit
- [SW40] aiohttp, licence (Apache-2.0). https://github.com/aio-libs/aiohttp
- [SW41] pywebview, README (a native window around a web component; no heavy GUI toolkit or web renderer bundled) and licence (BSD-3-Clause). https://github.com/r0x0r/pywebview
- [SW42] pywebview documentation, Web engine (edgechromium on Windows, WebKit2 through GTK, QtWebEngine or QtWebKit through Qt) and Installation (the Qt recipe installs PyQt5). https://pywebview.flowrl.com/guide/web_engine.html, https://pywebview.flowrl.com/guide/installation.html
- [SW43] pywebview documentation, API: `window.create_file_dialog` (open, folder and save dialogs). https://pywebview.flowrl.com/api/
- [SW44] uPlot, README ("an interactive chart containing 166,650 data points in 25ms", the maker's figure). https://github.com/leeoniya/uPlot
- [SW45] MDN, WebGL2RenderingContext ("Baseline, widely available", across browsers since September 2021). https://developer.mozilla.org/en-US/docs/Web/API/WebGL2RenderingContext
- [SW46] MDN, WebGLRenderingContext: texImage2D() (internal formats; `R8` filterable, `R32F` not) and texSubImage2D(). https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/texImage2D, https://developer.mozilla.org/en-US/docs/Web/API/WebGLRenderingContext/texSubImage2D
- [SW47] MDN, OES_texture_float_linear (linear filtering of floating-point textures). https://developer.mozilla.org/en-US/docs/Web/API/OES_texture_float_linear
- [SW48] MDN, WebGL best practices ("effectively all systems support at least … MAX_TEXTURE_SIZE: 4096"). https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices
- [SW49] OpenWebRX, README (multi-user receiver for software-defined radios with a web interface using WebSocket and Canvas) and `htdocs/openwebrx.js` (one waterfall line per spectrum with `createImageData` and `putImageData`); licence AGPL-3.0. https://github.com/jketterl/openwebrx
- [SW50] VisPy, README (2D and 3D visualisation on the graphics card through OpenGL, with Qt widgets) and licence (BSD-3-Clause). https://github.com/vispy/vispy
- [SW51] PyQtGraph documentation, ImageItem (lookup tables, 8-bit tables of at most 256 entries, performance guidance). https://pyqtgraph.readthedocs.io/en/latest/api_reference/graphicsItems/imageitem.html
- [SW52] WebAssembly Community Group, feature status (`features.json` behind webassembly.org/features: fixed-width SIMD and threads per browser and runtime). https://webassembly.org/features/, https://github.com/WebAssembly/website/blob/main/features.json
- [SW53] MDN, SharedArrayBuffer, "Security requirements" (secure context and cross-origin isolation). https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/SharedArrayBuffer
- [SW54] A. Jangda, B. Powers, E. D. Berger, A. Guha, "Not So Fast: Analyzing the Performance of WebAssembly vs. Native Code", 2019 USENIX Annual Technical Conference, pp. 107–120, abstract and §1 (p. 107). https://www.usenix.org/conference/atc19/presentation/jangda
- [SW55] Wasmtime, README and licence (Apache-2.0). https://github.com/bytecodealliance/wasmtime
- [SW56] Wasmer, licence (MIT). https://github.com/wasmerio/wasmer
- [SW57] Pyodide, README (CPython for WebAssembly; NumPy, pandas, SciPy, Matplotlib and scikit-learn ported) and licence (MPL-2.0). https://github.com/pyodide/pyodide
- [SW58] WebAssembly Core Specification, Binary Format, Modules (section identifiers and layout). https://webassembly.github.io/spec/core/binary/modules.html
- [SW59] MDN, DecompressionStream() constructor ("Baseline, widely available", across browsers since May 2023; formats `gzip`, `deflate`, `deflate-raw`, `zstd`, with some parts varying in support). https://developer.mozilla.org/en-US/docs/Web/API/DecompressionStream/DecompressionStream
- [SW60] MDN, TypedArray ("Typed arrays always use the platform's native byte order"; a `DataView` for a stated byte order) and DataView. https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/TypedArray, https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/DataView
- [SW61] Microsoft, .NET documentation, Latency modes (`LowLatency`, `SustainedLowLatency`). https://learn.microsoft.com/en-us/dotnet/standard/garbage-collection/latency (copies of SW61–SW67 in `sources/software_stack/engine_language/`)
- [SW62] The Rust Programming Language, chapter 16, Fearless Concurrency. https://doc.rust-lang.org/book/ch16-00-concurrency.html
- [SW63] wasapi crate, README (shared and exclusive modes, event-driven and polled buffering; licence MIT) and API documentation of `AudioCaptureClient::read_from_device`, `BufferInfo` and `BufferFlags` (version 0.28.0). https://github.com/HEnquist/wasapi-rs, https://docs.rs/wasapi/latest/wasapi/struct.BufferInfo.html
- [SW64] rtrb, README ("A wait-free single-producer single-consumer (SPSC) ring buffer for Rust"; MIT or Apache-2.0). https://github.com/mgeier/rtrb
- [SW65] RustFFT, README (automatic AVX and SSE4.1 acceleration). https://github.com/ejmahler/RustFFT
- [SW66] PyO3, README (Rust bindings for Python; Apache-2.0 or MIT). https://github.com/PyO3/pyo3
- [SW67] CamillaDSP, README (engine written in Rust; ALSA, PulseAudio, PipeWire, Jack, Wasapi, ASIO and CoreAudio for capture and playback; RustFFT, tungstenite WebSocket server; GPLv3 or MPL-2.0, ASIO builds GPLv3 only) and `backend_wasapi.md` (shared and exclusive modes). https://github.com/HEnquist/camilladsp
- [SW68] crates.io records of windows, wasapi, alsa, rtrb, rustfft, realfft, memmap2, tokio-tungstenite, pyo3, cpal, asio-sys, arc-swap, crossbeam-channel, rayon and assert_no_alloc (versions, licence fields and descriptions, read 7 December 2026). https://crates.io/
- [SW69] The Rustonomicon, Data Races and Race Conditions ("Safe Rust guarantees an absence of data races"; "Rust does not prevent general race conditions"). https://doc.rust-lang.org/nomicon/races.html
- [SW70] The Rust Programming Language, chapter 16: Using Message Passing to Transfer Data Between Threads, Shared-State Concurrency (mutex: "the type system won't let us access the inner i32 otherwise"), and Extensible Concurrency with the Send and Sync Traits. https://doc.rust-lang.org/book/ch16-02-message-passing.html, https://doc.rust-lang.org/book/ch16-03-shared-state.html, https://doc.rust-lang.org/book/ch16-04-extensible-concurrency-sync-and-send.html
- [SW71] Rayon, README ("guarantees data-race freedom"). https://github.com/rayon-rs/rayon
- [SW72] Rust standard library, `std::thread::scope` ("scoped threads can borrow non-'static data"). https://doc.rust-lang.org/std/thread/fn.scope.html
- [SW73] The Rust Reference, Behavior not considered unsafe (deadlocks first in the list). https://doc.rust-lang.org/reference/behavior-not-considered-unsafe.html
- [SW74] assert_no_alloc, README (no-allocation zones for real-time code such as audio callbacks). https://github.com/Windfisch/rust-assert-no-alloc
- [SW75] Clang documentation, ThreadSanitizer ("detects data races"; typical slowdown 5x–15x, memory overhead 5x–10x). https://clang.llvm.org/docs/ThreadSanitizer.html
- [SW76] cppreference, std::memory_order (release and acquire operations, release-acquire ordering). https://en.cppreference.com/w/cpp/atomic/memory_order
- [SW77] cppreference, C arithmetic operators, "Overflows" ("Unsigned integer arithmetic is always performed modulo 2^n"). https://en.cppreference.com/w/c/language/operator_arithmetic
- [SW78] cppreference, std::atomic::is_always_lock_free. https://en.cppreference.com/w/cpp/atomic/atomic/is_always_lock_free
- [SW79] Analog Devices, Tutorial MT-085, "Fundamentals of Direct Digital Synthesis (DDS)": tuning equation (Eq. 1, p. 3), phase truncation to the top bits (p. 3), and Figure 4, spurs at least 90 dB down for 15-bit phase truncation (p. 4). https://www.analog.com/media/en/training-seminars/tutorials/MT-085.pdf; analog.com did not answer automated requests, so it was read from the Internet Archive copy of 11 June 2025, http://web.archive.org/web/20250611145449id_/https://www.analog.com/media/en/training-seminars/tutorials/MT-085.pdf (copy in `sources/software_stack/dds/`)
- [SW80] Microsoft, Install WSL (`wsl --install` installs WSL and the Ubuntu distribution). https://learn.microsoft.com/en-us/windows/wsl/install (copies of SW80 and SW81 in `sources/software_stack/build_tools/`)
- [SW81] Microsoft, AddressSanitizer for MSVC (`/fsanitize=address`; incompatible with edit-and-continue, incremental linking and `/RTC`) and AddressSanitizer known issues. https://learn.microsoft.com/en-us/cpp/sanitizers/asan, https://learn.microsoft.com/en-us/cpp/sanitizers/asan-known-issues
