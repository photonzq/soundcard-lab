## Survey of Spectrum Lab, Soundcard Oscilloscope and the QA40x software

I used curl with a generic client name and no personal data in any header or query. Every page was read today, 7 December 2026. Each download sits in its own new folder under `sources/parity/` (subfolders `speclab`, `zeitnitz` and `qa40x`). I read every PDF as rendered PNG images, and used text extraction only to find pages. I spawned no agents, installed nothing and ran no downloaded executable.

**Caveats you should know first**
- **The Soundcard Oscilloscope site is offline.** zeitnitz.eu/scope_en now shows only "This page is under construction and will be relaunched soon". The Internet Archive CDX index shows that the real page was last captured on 20 Dec 2024, and every capture from 7 Jan 2025 onward is the placeholder. All Zeitnitz facts below therefore come from archived captures: the Dec 2024 page, the v1.47 manual PDF and the WaveIO 1.08 manual.
- **QA40xPlot is not a QuantAsylum project.** It is at github.com/MZachmann/QA40xPlot (MIT licence, © 2025 Mark Zachmann), forked from github.com/breedj/qa40x-audio-analyser. PyQa40x is a QuantAsylum project.
- **The full QA40x REST reference was not read.** It is only served by the running application at http://localhost:9402, so the endpoint list below comes from QuantAsylum's QA402_REST_TEST client source and the wiki, and may be incomplete.
- **The QA40x manual I read is the 2022 one.** The shop links "QA40x User Manual Rev 1.20, February 2022". The application installs a newer manual (Help→Open User Manual PDF), which I could not read without installing the program.

Labels used throughout: "(inference)" marks my own reasoning, "(unverified)" marks something I could not confirm at the source, and "not documented" means I found nothing in the pages I read.

Short URL bases used in the citations:
- **SL:** `https://www.qsl.net/dl4yhf/speclab/`
- **ZA:** `https://web.archive.org/web/<timestamp>id_/`
- **QW:** `https://github.com/QuantAsylum/QA40x/wiki/`
- **QR:** `https://github.com/QuantAsylum/QA40x/releases/tag/`
- **QM:** QA40x_Users_Manual.pdf, Rev 1.20, February 2022

---

## 1. Spectrum Lab (Wolfgang Büscher, DL4YHF)

### A. Identity and licence
- **Maker and country.** The author is Wolfgang "Wolf" Buescher (DL4YHF), per SL index.htm, heading "Preface and Help Index". Germany is an inference from the DL callsign prefix and from the phrase "this part of Germany" in the Bat Converter section of https://www.qsl.net/dl4yhf/spectra1.html.
- **Current version.** spectra1.html (header, "Last updated: July 2025") says "Current stable version: Spectrum Lab V3.1 b3 (2025-07-26)" and "Most recent beta: none".
- **Conflicting version statements on the same site.**
  - The download section of spectra1.html describes install_speclab.zip as "V3.1 b1, compiled 2025-01", and still lists a beta installer dated 2023-02-28.
  - The help index says "Program Version: V2.96 or later, Revision Date 2021-05-14 or later".
  - SL revision.htm stops at "V2.98 .. V2.99, anno 2023".
  - The help pages are therefore older than the program.
- **Licence and price.** It is freeware and costs nothing. The help index says "Because this program is freeware…" and the Disclaimer says "I will not sell it, and no-one else is allowed to".
- **Source code.** It is closed source (inference: no source download is offered, and SL fftinfo.htm says "if you have access to the sourcecodes"). Only interface sources are published: the FFT filter plugin kit, the sound-utility sources containing `audiomsg.h`, and the WM_COPYDATA protocol (spectra1.html, Download section).

### B. Stack and audio input
- **Language.** It is written in C/C++ with Borland C++Builder (V6 is named in SL ext_comms.htm §3.4.2). revision.htm (V2.96–2.97) calls it a "Borland C++Builder-based project", and ext_comms.htm §3.4 says the HTTP server is "exclusively written in C / C++".
- **Operating systems.**
  - spectra1.html: "Windows 98 to Windows 10 (not sure about later versions…), and Linux/WINE".
  - SL startins.htm §1: Win95, 98, ME, 2k, XP, 7 and 8, or Linux with Wine.
  - SL troubles.htm §8.3: on Windows 11 the unsigned installer is refused.
- **Windows audio interfaces.**
  - **Multimedia drivers.** Device entries beginning with a number are "standard multimedia drivers" (SL settings.htm, "Audio Settings and 'special' input devices"). revision.htm V2.90 mentions the "WAVE-input (default method for soundcards)" and the WAVEFORMATEX versus WAVEFORMATEXTENSIBLE structures needed for 24-bit, which means MME/waveIn (inference).
  - **ASIO.** Supported since April 2006 (SL asiodrvr.htm). One ASIO driver at a time serves both input and output, and input channels are chosen from the driver's channel list.
  - **Not documented:** DirectSound, WASAPI shared or exclusive, and kernel streaming are mentioned nowhere in the pages I read.
  - **Other inputs:** ExtIO DLLs, SDR-IQ/SDR-14, PERSEUS, Icom radios over LAN/WLAN, an ADC on a COM port, audio over UDP or TCP, an Audio-I/O DLL, the Winamp plugin, and Ogg/Vorbis web streams (settings.htm audio section; SL audio_via_COM_or_UDP.htm).
- **Sample rates.** 8000 to 192000 S/s; higher with SDR hardware (spectra1.html Features; settings.htm "Sampling Rate"). There is a sample-rate divisor, and further FFT decimation.
- **Bit depth.** Normally 16 bits, with 24 bits on some cards (settings.htm "Bits per sample"). Logged WAV files can be 16 or 24 bit (settings.htm "Wave file settings"), and floating-point samples have been allowed since V2.81 (revision.htm).
- **Channels.** Mono or stereo. Inputs 3 and 4 (taps X0/Y0) were added in 2021-10 and tested with a Behringer UMC404HD (SL circuits.htm, Signal Source Selector). The analyser shows up to 4 channels (SL specdisp.htm, "Multiple channels").
- **Lost buffers: yes.**
  - The Debugging window's Debug tab has counters LostIn ("lost input buffers, caused by audio thread not being serviced for too long") and LostOut, plus RxErrors, TxErrors, InBuff % and OutBuff % (SL troubles.htm §3).
  - The ADC block in the circuit window turns yellow on input buffer overflow (startins.htm §3.2, "Avoiding audio drop-outs"; the fix there is the "Audio thread priority" setting).
  - The output buffer level shows ADC/DAC rate mismatch, and output resampling corrects it (settings.htm, "Bad soundcards with different sample rates").
  - pam().abs_phase is immune to lost ADC samples when a GPS reference is used (SL phase_amplitude_monitor.htm).

### C. Features

**C1. Oscilloscope with trigger and trace measurements: partly** (SL tdscope.htm).
- The Time Domain Scope has one or two channels, Y(t) and X/Y (Lissajous) modes, and an adjustable persistence.
- Trigger modes are OFF, AUTO, NORMAL and SINGLE SHOT, with rising or falling slope.
- Trigger sources are a sync-interval generator, Ch1, Ch2, or the external "Universal Trigger Block", which has hysteresis (circuits.htm).
- It has AC/DC coupling, pretrigger from 0 to 100 %, and a level of ±100 % of full scale.
- A triggered average runs over 4 to 32768 scans, with per-sample moving averages.
- Other controls: decimation, display buffer size, zoom and scroll.
- **Trace measurements are minimal.** Only the interpreter functions `tds.ch[X].ampl` and `tds.ch[X].phase` are documented. The former phase meters were moved to pam().
- **Not documented:** frequency, RMS, peak-to-peak or crest-factor readouts on the trace.
- The small monitor scopes turn red within 3 dB of clipping (circuits.htm, "Monitor Scopes").

**C2. Averaged FFT, windows, octave bands, zoom FFT, spectrogram: mostly yes.**
- **Windows** (settings.htm "FFT window function" and "New FFT windowing functions", May 2014):
  - Rectangle, Hamming, Hann, Gauss and Nuttall "4B" (NENBW 2.0212 bins, sidelobes −93 dB).
  - Flattop 5F (4.3412 bins, −57.3 dB), Flattop 5M (3.8852 bins, −89.9 dB) and the Heinzel windows HFT95, HFT144D, HFT196D and HFT248D.
  - The FFT normally uses 32-bit float. HFT196D reaches rounding noise near −195 dBFS, and HFT248D needs a special 64-bit build.
- **Averaging** (specdisp.htm, "Spectrum Averaging (Overview)"): a leaky-integrator "internal average"; a "waterfall line average"; a triggered average; and a long-term average with optional exponential decay (since 2011-11). There is also Gaussian bin smoothing.
- **FFT size.** index.htm says 256 to 65536 samples. settings.htm shows an example with a 512×1024-point FFT at 96 kS/s, apparently reached through decimation.
- **Zoom FFT: yes.** "Decimate FFT input… This is what other authors later called 'Zoom FFT'", plus "complex input with internal frequency shift" (settings.htm "FFT settings").
- **Chosen frequencies: yes.** Options are pam(f) (phase_amplitude_monitor.htm), Goertzel filters (SL frqcalib.htm, "Goertzel Filters"), and peak_a/peak_f over a frequency range (SL interpr.htm).
- **Fractional-octave bands: not documented.** Only a logarithmic frequency axis exists (settings.htm display part 2).
- **Spectrogram: yes.** There are waterfall, multi-strip, reassigned, 3D, correlogram and "second spectrogram" views (specdisp.htm). Further display aids are a peak-hold curve, a range-average curve, and CH1−CH2 or CH2−CH1 spectrum math (settings.htm).

**C3. Counter, true-RMS meter, sound level meter.**
- **Frequency counter: yes** (circuits.htm, "Counter / Timer"). It works in the time domain with trigger level, hysteresis, slope, gate time and holdoff. `counter.freq` uses pulse timestamps, so the resolution is better than 1 Hz at a 1 s gate. `counter.event_count` counts events.
- **True-RMS voltmeter: no.** `veff(f1,f2)` is spectral, and the help says "Unlike a 'true RMS' voltmeter, this function is frequency sensitive" (interpr.htm, "Calculation of effective voltages").
- **Sound level meter with A, C or Z weighting: not documented.**

**C4. Signal generator** (SL sign_gen.htm).
- **Waveforms: yes.** Three generators offer sine, triangle, sawtooth, rectangle or arbitrary. Frequency runs from 0.1 Hz to fs/2 in 0.1 Hz steps, with a maximum level of 0 dB.
- **Noise: yes.** One white Gaussian noise generator.
- **Modulation: yes.** AM and FM modulators with sine, triangle, sawtooth, rectangle or arbitrary waveform.
- **Sweeps: partly.** FM with a sawtooth modulator gives a "linear sweep". A log sweep is not documented.
- **Multitone: partly.** Up to three tones (two-tone and three-tone tests). Periodic noise is not documented.
- **MLS: not documented.**
- **Arbitrary waveform: yes.** A 1024-point table filled by graphical editing, from a short audio file (up to 1024 points), or from an interpreter formula.
- **Bursts: yes.** `generator[N].trigger_cycles` emits N cycles.
- **Phase lock to GPS or timestamps: yes.**
- **Spectral purity.** With the "use table" option, spurious products are at least 90 dB below the carrier; with FPU calculation, at least 150 dB below.
- **Not documented:** a tone locked to an FFT bin, dither and the J-test.

**C5. Distortion and noise measurements.**
- **THD and harmonic levels: not documented.** No THD function exists in the interpreter list in interpr.htm.
- **SINAD: yes.** `sinad(#ch, f_center, notch_width, filter)` with filter 0 = flat, 1 = C-MESSAGE, 2 = CCITT P53; the default notch width is 30 Hz (interpr.htm "SINAD calculation"; SL sinad_calc.txt).
- **Noise level and SNR: yes.** `noise(f1,f2)` and `noise_n()` (normalised to 1 Hz bandwidth), and an SNR built from avrg() and noise() (interpr.htm).
- **Intermodulation: partly.** Quick Settings → "Radio Equipment Tests" includes a "two-tone test (with calculation of 3rd-order intermodulation products)" (SL controls.htm, "Quick Settings").
- **Not documented:** ENOB, AES17 dynamic range, SMPTE, DIN, CCIF, DFD, MD and DIM intermodulation, multitone TD+N, distortion against frequency or level, and crosstalk.

**C6. Frequency and impulse response: partly.**
- **Transfer function against a reference channel, response to noise: partly.** CH2−CH1 spectrum subtraction with generator noise; the example configuration is SpecDiff.usr (settings.htm "Mathematics"). No coherence is computed.
- **Reference spectrum: yes.** It can be picked from the live spectrum or the long-term average, subtracted, and saved or loaded as a `.REF` text file (SL refcurve.htm). The help suggests using it for an IF filter response measured with noise.
- **Clock-drift correction: yes.**
  - A one-time sample-rate calibration table.
  - Continuous sample-rate calibration against GPS 1 PPS, VLF MSK transmitters or Goertzel-tracked references (frqcalib.htm, "Continuous calibration of the sample rate").
  - Output resampling for ADC/DAC rate mismatch.
- **Not documented:** log-sweep impulse response, MLS, stepped-sine response, IR windows, minimum phase, group delay, fractional-octave smoothing and decay views.
- **Loopback calibration: partly**, through reference-curve subtraction (inference).

**C7. Impedance, component values, Thiele–Small: not documented.**

**C8. Microphone correction, SPL, ISO 3382, STI, EQ design, directivity: not documented.** The reference-curve subtraction could act as a microphone correction (inference).

**C9. Units, recording, files, automation, uncertainty.**
- **Calibration in physical units: yes.** "Max ADC input voltage" is entered in volts peak, and display units include V, W, dB, dBuV and dBfs (settings.htm "Amplitude Calibration", "FFT output unit").
- **Recording to disk: yes.** WAV or Ogg logging of any circuit node, with filename templates; a triggered recorder with pre-trigger (SL wavfiles.htm, SL trig_rec.htm).
- **Offline analysis of files: yes.** "Fast File Analysis" runs faster than real time, "Analyse and Play" plays back, and Ogg/Vorbis, raw headerless data, SETI 8-bit I/Q and MP3 (through a Winamp 2 plugin) are accepted (wavfiles.htm §3).
- **Export and import: yes.** See section D.
- **Automation and scripting: yes.** See section D.
- **Simulated input: yes.** The generator output "can be added to the input of the processing chain" (sign_gen.htm intro).
- **Uncertainty estimates: not documented.** `sigma()` is only the spectral standard deviation.
- **Pulse-height spectrum: no.** The counter counts Geiger pulses (GeigerCounter.usr) but does not analyse pulse heights.

**C10. Other features relevant to a measurement program.**
- **DSP blackboxes** (circuits.htm "DSP Black Boxes"): four of them, each offering adder or multiplier, IIR bandpass, delay line, an advanced hum filter, a hard limiter, a noise blanker, DC reject and DC measurement, AM/FM/SSB modulators and demodulators (including wideband FM), AGC and a chirp filter.
- **Other processing:** an input preprocessor with decimation, a frequency converter, an FFT-based filter (autonotch, denoiser, pitch shift, I/Q, plugins), FIR and IIR filters (SL filters.htm), and Paul Nicholson's multi-stage hum filter.
- **Monitoring and logging:** the phase and amplitude monitor pam(), the watch list and history plotter (SL watchwin.htm), and periodic, scheduled and conditional actions plus screen capture (SL perisced.htm).
- **Decoders:** a time-signal decoder (DCF77, MSF, HBG), GPS NMEA and DGPS decoders, and a digimode terminal (PSK31, BPSK, QPSK, FSK, Hell, MSK, DTMF) (index.htm Features).
- **Other:** colour direction finder, web audio streams with GPS timestamps (SL webstreams.htm), an OpenWebRX-style server, CAT/CI-V rig control, multiple instances and command-line arguments.

### D. Automation and data formats
- **Settings.** Stored as an INI file (SETTINGS.INI, MCONFIG.INI, user `*.USR` files), described as editable by hand (settings.htm "Settings and Configuration Files"). The file format itself is not fully documented.
- **Audio files.** WAV files may carry an extra RIFF "inf1" chunk, which is documented: key=value pairs `sr`, `rf`, `ut` (Unix time), `glat`, `glon`, `masl`, `kmh`. Optional `*.aux` files hold GPS data (wavfiles.htm §7–8). Ogg/Vorbis and raw formats are also used. The UDP/TCP "VT block" stream structures are documented in webstreams.htm ("Internals").
- **Exports.**
  - User-defined text export with up to 30 columns, any separator (TAB or ';' for Excel), and a format string per column, written to two files (SL textexpt.htm).
  - FFT export to text with timestamp, BinW_Hz and F1_Hz columns, plus the commands `fft.export.*`.
  - `spectrum.save` writes the same format as the `.REF` reference curve.
  - The plot buffer can be exported to ASCII (watchwin.htm).
  - The spectrum buffer is served as JSON by the HTTP server (revision.htm V2.79/V2.82).
- **Scripting.**
  - A built-in interpreter with commands and functions, the "conditional actions" (with breakpoints and single-step), and programmable buttons (interpr.htm, perisced.htm).
  - The integrated HTTP server allows JavaScript remote procedure and function calls (ext_comms.htm §3 and §3.9).
  - WM_COPYDATA messages, documented at https://www.qsl.net/dl4yhf/yhf_comm/yhf_comm_info.htm (that page was not read).
  - The command line and `exec`.
  - An FFT-filter plugin DLL interface in C.

---

## 2. Soundcard Oscilloscope (Christian Zeitnitz)

### A. Identity and licence
- **Maker and country.** Christian Zeitnitz. The archived privacy page gives an address in Essen, Germany, and invokes German law (ZA 20190722003244 …/scms/datenschutz).
- **Version.** "scope V1.47"; the change notes are "Fix the Audio Recorder; Arduino as an audio source" (ZA 20241220202657 https://www.zeitnitz.eu/scope_en, "Downloads"). The manual is headed "C. Zeitnitz 11/2019" and its PDF was created on 2019-12-02. The page footer reads "Letzte Änderung: 12. October 21". The first archived capture of the v1.47 manual is from 2021-10-19, so v1.47 was probably released around October 2021 (inference).
- **Status.** The live site shows only the placeholder (read today), so v1.47 appears to be the last version (inference).
- **Licence.**
  - "This Software and all previous versions are NO Freeware!"
  - Use is free for private and non-commercial use in educational institutions.
  - Commercial use needs a licence (ShareIt product 300341159), and a private donation licence is offered (product 300341154).
  - Distribution and sale are prohibited (scope_en, "Terms of usage and licenses"; manual §4).
  - The source is closed.
- **Prices.** The only figures I found are archived ShareIt pages from January 2018, for version 1.46: private licence USD 13.24 and commercial licence USD 46.05 (ZA 20180104090635 and 20180112224837 http://www.shareit.com/product.html?productid=…). Current prices are unverified.

### B. Stack and audio input
- **Language.** Built in National Instruments LabView, with sound I/O through Zeitnitz's WaveIO DLL (scope_en, "Additional features"). It needs the LabView Run-Time 7.1.1 (manual §7, troubleshooting). The formula generator uses muParser.
- **Operating systems.** The web page says Windows 2000, XP, Vista, 7, 8 and 10, 32- and 64-bit. The manual's §1 says Windows 2000, XP, Vista, 7 (x64) and 8.
- **Windows audio interfaces.**
  - The Scope manual says only that it uses "the Windows interface" and the Windows mixer (manual §3).
  - It lists loopback devices that capture what is played to an output device (§3.9.1).
  - WaveIO 1.08 (December 2017) supports "Windows Sound API, WASAPI or the ASIO API", WASAPI exclusive mode (since 1.07), and loopback "(utilizes WASAPI)" (WaveIO manual §1 and §8; ZA 20241214141907 https://www.zeitnitz.eu/waveio).
  - The Scope's loopback feature therefore implies WASAPI loopback (inference).
  - Whether the Scope exposes ASIO or exclusive mode to the user is not documented (unverified).
  - `AcceptRate=DEVICE` restricts it to formats the hardware supports; `AcceptRate=MIXER` lets Windows resample (manual §3.10).
- **Sample rates, bit depth, channels.**
  - The default is 44.1 kHz and 16-bit; the settings tab only displays the format.
  - `SamplingRate` and `Bits` can be changed in settings.ini or in Expert Mode, for example 100000 (manual §3.9 and §3.10).
  - The device list shows only devices that support the chosen format (manual §3.10, "Addition information").
  - There are two input channels (left and right) and a two-channel generator.
  - An Arduino source can be used instead: inputs A0/A1 plus digital D3/D4 at 10 kHz, 8 or 10 bit (manual §3.10.3).
- **Lost buffers: not documented** in the Scope manual. WaveIO reports a "Buffer overrun/underrun occurred" error to the calling program (WaveIO manual p. 8), but whether the Scope shows it is unverified.

### C. Features (manual_scope_v147.pdf, cited by section and page)

**C1. Oscilloscope with trigger and trace measurements: yes.**
- Trigger modes are off, auto, normal and single, with a selectable edge; the threshold is set by mouse or entry. "Auto set" estimates time base and level and is unreliable below about 20 Hz (§3.1.3, p. 3).
- The time base spans 1 ms to 10,000 ms over the full screen (§3.1.2).
- Channel math gives sum, difference or product (§3.1.4).
- "Measure → Hz and volts" shows frequency, V p-p and V eff (RMS) per channel (§3.1.5, p. 4).
- Amplitude and time cursors show differences and 1/period, and stopped data can be zoomed (§3.1.7, pp. 4–5).
- **Not documented:** crest factor.

**C2. Spectrum: partly.**
- The frequency analysis shows each channel with log or dB scaling, auto-scale, peak hold, and zoom when stopped (§3.4, pp. 6–7).
- It uses a 120 ms data window by default (`FourierTimeWindow`) and `MaxFrequency` sets the upper display limit (§3.10).
- **Not documented:** a choice of window function, spectral averaging (only a 300 ms averaging time for the on-screen frequency value, §3.9), fractional-octave bands and zoom FFT. The zoom is a display zoom only.
- **Waterfall: yes.** A new line is computed every 120 ms by default, set by `FourierPeriod` (§3.6, p. 8).

**C3. Counter, RMS, sound level meter.**
- **Frequency and RMS: partly.** Only as the on-screen Hz and V eff readouts (§3.1.5).
- **Sound level meter: no.**

**C4. Signal generator** (§3.8, pp. 8–10; scope_en).
- **Waveforms: yes.** Two channels of sine, triangle, square (with duty cycle) and sawtooth, plus white and pink noise and a "Formula" mode. Amplitude runs 0 to 1, frequency 0 to 20 kHz in 0.5 Hz steps, and the phase between channels is adjustable.
- **Sweeps: yes.** From the main frequency to f_end over a set time (§3.8, p. 9).
- **Formula mode.** muParser expressions with variables t, a, f, w, wt, phi, fs and ns; noise functions rand(), white(), pink() and brown(); signal functions square(t,f,d), triangle(t,f), sawtooth(t,f) and pulse(t,b,T). Example 3 is a repeating damped sine (p. 10).
- **Multitone, bursts and modulation: partly.** Only through formulas (inference).
- **Arbitrary waveform: partly.** Formula only; loading from a file is not documented.
- **Not documented:** MLS, a tone locked to an FFT bin, dither and the J-test.

**C5. Distortion and noise: partly.**
- A "Total harmonic distortion … %" field is visible in the frequency-analysis screenshot (Figure 9, p. 7). The text describes only the "strongest frequency" output.
- **Not documented:** THD+N, SNR, SINAD, ENOB, IMD, distortion sweeps and crosstalk.

**C6. Frequency response: partly.**
- The "Transfer Function" (§3.5, p. 8) is the ratio of channel 2 to channel 1, driven by noise, a square wave or a sweep.
- Peak hold combined with white noise gives a transfer-function display (Figure 10, p. 7).
- **Not documented:** phase, coherence, impulse response, smoothing and drift correction.

**C7 and C8. Impedance, components, Thiele–Small, microphone and room measurements: no.**

**C9. Units, recording, files, automation, uncertainty.**
- **Calibration in volts: partly.** Amplitudes are "arbitrary units" (§3.1.1) unless a "Calibration of amplitude" factor in V/div is set from a known sine (§3.9, p. 11).
- **Recording to disk: yes.** The WAV Audio Recorder has three modes: trigger auto, trigger manual and record button. It writes limited chunks with 100 samples of silence and a cue point between them (§3.10.4, p. 15).
- **Offline analysis of files: not documented** (inference: it is possible only by playing the file through a loopback device).
- **Export: yes.** Graphs can be saved as BMP, JPG or PNG together with CSV data, using the locale's decimal separator (§3.7). On-screen values can be logged to CSV (§3.1.6).
- **Automation or scripting: no.**
- **Simulated input: yes.** "Send to scope" adds the generator signal to a scope channel (p. 9), and a "Scope Loopback" pseudo-device exists (§3.10.1).
- **Uncertainty and pulse-height spectrum: no.**

**C10. Other features.**
- X-Y mode with persistence from 0.01 to 10 s (§3.3).
- A 10th-order Butterworth low-pass, high-pass, band-pass and band-stop filter that can run in a separate window (p. 7).
- Per-channel signal inversion (`InvertSignalCH1/2`).
- `MaxSamplesScale` up to 100 for finer zoom.
- Language selection, unattended MSI installation (§5), and customised paid versions (ZA 20241118040338 …/scope_sp_en).

### D. Automation and data formats
- **Settings.** settings.ini is a key=value file in %appdata%\scope, with keys `Expert_Mode`, `SamplingRate`, `Bits`, `AcceptRate`, `MaxFrequency`, `InvertSignal`, `FourierTimeWindow` and `MaxSamplesScale` (§3.10). Settings can also be saved to and restored from an XML file (§3.9).
- **Arduino.** Configured through usb_serial_devices.ini (§3.10.3).
- **Exports.** CSV and images (§3.7); the CSV log (§3.1.6); WAV with cue points (§3.10.4).
- **No scripting or SDK.** The separate WaveIO DLL plus its LabView library is a sound-card SDK for LabView, free for non-commercial use, with a commercial licence through ShareIt product 300424978 (waveio page).

---

## 3. QA40x application (QuantAsylum), with PyQa40x and QA40xPlot

### A. Identity and licence
- **Maker.** QuantAsylum USA LLC of Snoqualmie, WA, USA (QA403 product sheet footer; QM p. 2 "Legal").
- **Application version.** The current "Latest" release is **1.224, published 2026-10-07**; it fixes USB unplug detection. The newest pre-release is 1.223 (2026-05-23), which adds RT60, Path Delay II, a Farina chirp and the Wow and Flutter spectrum. There are 83 releases, the first being 0.98 on 2021-05-05 (GitHub releases API for QuantAsylum/QA40x).
- **Licence.** The application is free and closed source; the repository description reads "Releases (no source) for the QA402 and QA403". It "only works with the QA402 and QA403 hardware" (QA40x README). QM p. 2 says: "The EXE programs and provided APIs codes are use only with QuantAsylum products."
- **Hardware prices** (quantasylum.com Shopify product list, read today):
  - QA403: USD 599.00, marked unavailable. The product text says "7-Nov-2026: The QA403 is sold out. They will be back in stock in December."
  - QA402 [Retired]: USD 499.00.
  - "QA40x Software Application": USD 0.00.
- **PyQa40x.** MIT licence, © 2026 QuantAsylum. setup.py gives version 0.2.3; the last commit is 2026-05-27 (b893859).
- **QA40xPlot.** MIT licence, © 2025 Mark Zachmann. Version 1.4.6 is dated 7/02/26 in the US date format of its Help/ChangeLog.txt, and the last commit is 2026-07-29 (3ca28ff). It has no GitHub releases; it installs from mzachmann.github.io as a self-updating program.

### B. Stack and how the hardware is reached
- **QA40x application.**
  - Written in C# ("The QA40x application is written in C#", QW User-Windows).
  - Runs natively on Windows 10 and 11, and has been run under Mono on Linux; macOS is "potentially" possible (QA403 product page; QW Linux-and-MacOS; product sheet p. 2).
  - It uses WinForms (inference from the Mono windows.forms note).
- **Hardware link.**
  - The hardware is USB-powered and isolated, and needs no driver: Windows loads WinUSB automatically, and Linux uses libusb (QM p. 9; QW Linux-and-MacOS).
  - The link is "proprietary… bit-exact… immune from hidden sample rate conversions" (product page).
  - USB IDs are QA402 16C0:4E37, QA403 16C0:4E39, and 1FC9:0022 in bootloader mode.
  - PyQa40x uses libusb bulk endpoint EP2 in and out with 16384-byte reads, and reads the factory calibration from the hardware (PyQa40x stream.py, control.py).
- **Sample rates, bit depth, channels.**
  - 48, 96 and 192 kS/s, with ADC and DAC always at the same rate (product sheet p. 2).
  - 384 kS/s is an experimental ADC-only mode enabled with `-384K` (QR 1.160).
  - The ADC and DAC are 24-bit in the QA402 and 32-bit in the QA403 (QM p. 6).
  - There are two differential inputs (eight ranges from 0 to +42 dBV full scale, maximum +32 dBV) and two differential outputs (maximum +18 dBV single-ended) (QM p. 6, product sheet pp. 2–3).
  - A front-panel I2S output runs at 16 or 32 bits and 48 kS/s.
- **Windows audio interfaces.**
  - The hardware is not a sound card.
  - "PC Mirroring" copies Generator 1 to the PC's primary sound device (QR 1.171). Release 1.181 adds a choice of default, WASAPI shared or WASAPI exclusive mode for mirroring (QR 1.181; QW DAC-Measurements-With-a-Notch, "Notes on Mirroring").
  - A third-party ASIO driver, ASIO401 by dechamps, is mentioned in the PyQa40x README (not checked at its own repository).
- **Lost buffers: yes.**
  - The "ADC Overflow" annunciator means the ADC "had packets, but the USB didn't take them in time and so may have been lost". Release 1.198 made it fire less often spuriously.
  - "DAC Underflow" existed (QM p. 15) but was removed in 1.175 as too pessimistic.
  - The status bar shows USB voltage and current.
  - PyQa40x's Stream class performs no gap check (inference from the code).
- **REST interface.**
  - The application serves HTTP on localhost port 9402. Responses are JSON strings with a SessionId field, and time and frequency data come back Base64-encoded as arrays of doubles (QW QA40x-API).
  - Endpoints confirmed in QA402_REST_TEST's Qa402.cs:
    - GET: `/Status/Version`, `/Status/Connection`, `/AcquisitionBusy`, `/ThdDb/{f}/{fmax}`, `/ThdnDb/{f}/{fmin}/{fmax}`, `/SnrDb/…`, `/RmsDbv/{f1}/{f2}`, `/PeakDbv/…`, `/Data/Time/Input`, `/Data/Frequency/Input`.
    - PUT: `/Settings/Default`, `/Settings/LoadFromFile/{f}`, `/Settings/BufferSize/{n}`, `/Settings/SampleRate/{r}`, `/Settings/Input/Max/{dBV}`, `/Settings/AudioGen/Gen1/{On|Off}/{Hz}/{dBV}`, `/Settings/NoiseGen/{dBV}`, `/Settings/ExpoChirpGen/…`, `/Settings/OutputSource/{Sine|WhiteNoise|ExpoChirp|Off}`, `/Settings/Windowing/{…}`, `/Settings/Weighting/{AWeighting|None…}`, `/Settings/IdleGen/…`, `/Settings/I2sGen/…`.
    - POST: `/Acquisition`, optionally with a JSON body of user waveforms for the left and right outputs; `/AcquisitionAsync`; `/AuditionStart`; `/AuditionStop`.
  - Release notes add a N+D measurement (1.181), muting and display controls (1.203), and `/AutomatedTests` documentation pages.
  - The `-C` console option logs requests with timings; the wiki example gives 8 ms for a generator setting and 18–21 ms for a THD computation.
- **QA40xPlot.**
  - C#, .NET 9, WPF, x64 Windows 10/11.
  - Connects directly over USB with LibUsbDotNet 2.2.75 (code borrowed from QA40x_BareMetal and PyQa40x), or falls back to REST.
  - Can play through an external Windows sound device with NAudio 2.3.0 WasapiOut in shared or exclusive mode (Libraries/SoundUtil.cs; QA40xPlot wiki "Playing-an-External-Generator").

### C. Features (QA40x unless QA40xPlot or PyQa40x is named)

**C1. Oscilloscope with trigger and trace measurements: partly.**
- The TIME view shows the input or output waveform (QM p. 16).
- The Oscilloscope visualizer has cursors (QW Oscilloscope); zero-crossing trigger was added in 1.178, and L−R math and DC removal in 1.193/1.194.
- Time cursors show the 1/ΔX frequency (QM pp. 33–34).
- Measurement tiles give RMS dBV/dBu/dBr, Peak dBV/Vrms and Pwr W (QM p. 13).
- **Not documented:** crest factor and a frequency tile.
- QA40xPlot's Scope test is untriggered (Help/HelpSummary.html).

**C2. Averaged FFT, windows, octave bands, zoom FFT, spectrogram: mostly yes.**
- **Averaging: yes,** set by a count (QM p. 19). Release 1.221 fixed it to average power instead of amplitude, a correction of 0.2 to 0.5 dB.
- **Windows: yes.** RECT, HANN, FLAT TOP, BARTLETT and HAMMING (QM p. 21); Bartlett was replaced by Blackman-Harris in 1.171. User-defined windows can be written in C# (QW User-Windows, since 1.196).
- **FFT size:** up to 1M points, about 21.8 s at 48 kS/s (QW Amp-Dynamics).
- **Octave bands: partly.** A "Spectrum Octave Display" visualizer shows 1-octave and 1/3-octave bands (QR 1.203, 1.205), with bin centres aligned to ISO 266:1997 (QR 1.205).
- **Analysis at chosen frequencies: yes,** through the measurement band and the choice of fundamental (QM p. 22).
- **Not documented:** zoom FFT, spectrogram and waterfall.

**C3. Counter, RMS, sound level meter.**
- **Frequency counter: partly.** Peak markers and cursors give frequencies (QM p. 14). The Wow and Flutter visualizer computes the frequency of each cycle with statistics (QW Visualizer-Wow-and-Flutter).
- **RMS: yes,** but band-limited from the FFT (QM p. 21).
- **Sound level meter: partly.** A-weighting (QM p. 20), C-weighting (1.180), and User1/User2 weighting files (1.180). A dBSPL readout exists through microphone sensitivity in the RT60 and SPKR plug-ins. No Fast or Slow time weighting is documented.

**C4. Signal generator** (QM pp. 23–28).
- **Waveforms and noise: yes.** Two sines (Gen1 and Gen2), white noise, and a 5th "User Provided" mode through REST. Pink noise is not offered; the manual says white is preferred.
- **Multitone: yes.** Tones per octave with a total RMS level.
- **Sweeps: yes.** An exponential chirp, plus stepped sines in the automated tests.
- **Arbitrary waveform: yes.** User waveforms via REST, and WAV "Audition" playback of 24-bit integer or 32-bit float files (p. 32).
- **Tone locked to an FFT bin: yes.** "Round to eliminate leakage" (pp. 24–25).
- **Bursts: partly.** Ctrl+Space emits a single short burst; Amp Dynamics builds envelope bursts (CEA-490 style); Path Delay uses a single-cycle burst.
- **J-test: yes.** A J-Test WAV export (Fs/4 square plus Fs/192 LSB square), added in 1.203.
- **Not documented:** MLS, AM/FM modulation and dither.

**C5. Distortion and noise measurements.**
- **THD and harmonics: yes.** THD in dB or %, THD+N, SNR, N−D, N+D, gain and the THD bargraph (QM p. 13; QR 1.171).
- **SINAD and ENOB: QA40x not documented.** QA40xPlot computes SINAD and ENOB in its spectrum summary (ViewModels/Subs/ThdChannelViewModel.cs).
- **Intermodulation:**
  - The QA40x has SMPTE and ITU/CCIF tests with a selectable order. Release 1.198 changed the summing method, so newer figures are about 3 dB more pessimistic (QW IMD-Measurements).
  - QA40xPlot's IMD presets are SMPTE 60 Hz/7 kHz 4:1, DIN 250 Hz/8 kHz 4:1, CCIF 19/20 kHz 1:1, AES-17 MD 41 Hz/7993 Hz 4:1, AES-17 DFD 18/20 kHz 1:1 and TDFD Phono 3005/4462 Hz 1:1 (ViewModels/ImdViewModel.cs lines 20–25).
- **Distortion against frequency and level: yes.** Plug-ins AmpThdVersusFrequency, AMP Gain and Distortion versus Level, PWR THD versus Frequency, PWR THD versus Power Watts and PwrImdWatts (QR 1.212–1.216). QA40xPlot has "THD vs Frequency" and "THD vs Amplitude" tests.
- **Crosstalk: yes** (QW Amp-Crosstalk; QA40xPlot).
- **Not documented:** AES17 dynamic range and multitone TD+N. DAC Linearity and DAC Measurements with Notch exist (QW pages of those names).

**C6. Frequency and impulse response: mostly yes.**
- **Log-sweep response: yes.** Expo-chirp mode with an optional window: the response is a complex division, followed by an inverse FFT to an impulse response, then half-Hann windows (QM p. 27).
- **Reference channel: yes.** "Use Right Channel as Reference" (QW Frequency-Response-with-Right-Channel-as-Reference).
- **Phase and group delay: partly.** Phase is shown with the right-channel reference. Group delay was added in 1.222 and is marked "not validated"; Farina analysis came in 1.223.
- **Smoothing: yes.** Octave smoothing in the FR dialog (QM p. 28) and 1/N smoothing in SPKR Impedance.
- **Masks: yes.** Pass/fail mask files (QM pp. 28–29).
- **Long path delays: yes.** Latency compensation and Path Delay by cross-correlation (QW pages).
- **Triggered sweeps: yes.** For DUTs without an analog input, via an exported chirp WAV (QW Triggered-Sweeps).
- **Decay views: partly.** RT60 by Schroeder integration (QR 1.223).
- **Stepped-sine response: QA40xPlot yes** ("Response" and "Gain/Bode" tests). In QA40x, an AmpFrequencyResponse plug-in exists, but whether it steps sines is unverified.
- **Clock-drift correction: not applicable.** The ADC and DAC share a clock. External DACs are handled only by settling pauses; QA40xPlot estimates the latency.
- **Not documented:** coherence, MLS and minimum phase.

**C7. Impedance and components: yes.**
- **Speaker impedance:** SPKR Impedance with a sense resistor; Thiele–Small parameters by the added-mass method (1.192, with Le and Cms fixes in 1.193/1.194 and 1.223) (QW Speaker-Impedance-Testing).
- **Components:** MISC RLC computes R, L and C (QW RLC-Measurements, MISC-RLC-Measurements).
- **Other impedance tests:** MISC Input Impedance with an external resistor (1.189); DAC Output Impedance; PWR Output Impedance with damping factor.
- **QA40xPlot:** impedance with a series reference resistor, showing magnitude and phase.
- **Not documented:** Q and D.

**C8. Microphone, SPL, room, speech, EQ, directivity: partly.**
- **Microphone correction: yes.** A user weighting file of (frequency, dB) pairs is subtracted from the display (QM p. 20); RT60 uses a calibration file loaded this way.
- **SPL: yes.** Microphone sensitivity in the plug-ins; a dBr axis with a custom title such as "dBSPL" (QM p. 18).
- **Room parameters: partly.** RT60 with T30 for full, low, mid and high bands, plus C50 and D50, explicitly "not … standards-compliant ISO 3382" (QW RT60).
- **Not documented:** STI, EQ design and directivity.

**C9. Units, recording, files, automation, uncertainty.**
- **Calibration in physical units: yes.** Absolute dBV with a factory calibration of ±2 % (QM p. 9). The Help→Verify Calibration routine traces calibration to a 6.5-digit DVM and writes an HTML report (QW Verifying-Calibration-Automatically, 1.221).
- **Recording to disk: yes.** "Export as WAV" (1.171).
- **Offline analysis of files: yes.** Import WAV, treated as absolute since 1.222.
- **Export: yes.** Frequency-series export (V/√Hz option, 1.222; exact file format unverified), WAV, chirp WAVs and J-Test WAV.
- **Automation: yes.** REST, the Tractor test sequencer, `-headless` mode (1.167), PyQa40x and QA40x_BareMetal.
- **Uncertainty: partly.** Only the calibration-verification bound, for example ±0.39 %.
- **Pulse-height spectrum: no.**

**C10. Other features.**
- Automated-test plug-ins with documentation at localhost:9402/AutomatedTests (QM p. 35; QW Test-Plugins).
- Rub and Buzz, SPKR Chirp Compression, SPKR THD versus Frequency with tone bursts, and Amp Dynamics.
- The Residual visualizer (a notch removing the fundamental), Wow and Flutter (with a DIN-weighted spectrum in 1.223), and the Filter Explorer.
- The DAC tests use PC mirroring.
- Front-panel I2S output.
- QA40xPlot adds snapshots and overlays, DUT voltage modes (input voltage, output voltage or output power), and auto-ranging.

### D. Automation and data formats
- **Native files.**
  - `.Settings` files contain tags; XML is an inference.
  - The mask file format is documented as "# QuantAsylum Mask File" followed by lines of frequency, minimum dB, maximum dB (QM p. 28).
  - The user-weighting file is documented as lines of "frequency, dB" (QM p. 20; spaces are also allowed since 1.110).
  - User windows are C# `.cs` files (QW User-Windows).
  - The default import and export folder is MyDocs\QA40x\TraceData (1.175).
- **QA40xPlot formats.** `.plt.zip` files containing JSON, `.cfg` configuration files in JSON, and export to FRD and ZMA text formats (QA40xPlot Help/HelpSummary.html; MainViewModel.cs).
- **PyQa40x.** A Python library depending on numpy, scipy, matplotlib and libusb1. It provides chirp and inverse filter, THD, THD+N, RMS, dBSPL and RT computations, and example scripts for coherent averaging, cross-correlation, energy decay, a frequency mask and pink noise.

---

## Pages and documents read (all on 7 December 2026)

### Spectrum Lab
- https://www.qsl.net/dl4yhf/spectra1.html, read in full.
- Read in full under https://www.qsl.net/dl4yhf/speclab/: index.htm, a_to_z.htm, tdscope.htm, sign_gen.htm, refcurve.htm, asiodrvr.htm and sinad_calc.txt.
- Read in the sections named above: settings.htm, specdisp.htm, circuits.htm, interpr.htm, filters.htm, wavfiles.htm, textexpt.htm, watchwin.htm, ext_comms.htm, frqcalib.htm, revision.htm, startins.htm, troubles.htm, phase_amplitude_monitor.htm, controls.htm and audio_via_COM_or_UDP.htm.
- Downloaded but only searched for keywords: perisced.htm, trig_rec.htm, webstreams.htm, digiterm.htm, fftinfo.htm, freqlist.htm and spreplay.htm.
- https://www.qsl.net/dl4yhf/revision.txt returned HTTP 404.
- SpecLab_Manual.pdf was not read.

### Soundcard Oscilloscope
- https://www.zeitnitz.eu/scope_en, live: the placeholder only.
- Internet Archive CDX queries for scope_en, scms/scope_en, scope, scope_faq, waveio and getfile.
- Archive captures:
  - 20241220202657 https://www.zeitnitz.eu/scope_en, read in full.
  - 20241126234121 …/scope_faq, read in full.
  - 20241214141907 …/waveio, read in full.
  - 20241118040338 …/scope_sp_en, read in full.
  - 20241214135859 …/scms/scope_en, which served the home page.
  - 20190722003244 …/scms/datenschutz, searched only.
- PDF manuals:
  - 20241125191520 https://www.zeitnitz.eu/getfile?name=scope%2Fmanual_scope_v147.pdf: all 18 pages rendered and read.
  - 20201231060624 https://www.zeitnitz.eu/scms/getfile?name=waveio/waveio_108.pdf: pages 1, 2, 6, 7 and 8 read.
- ShareIt product pages: 20180104090635 (productid 300341154) and 20180112224837 (productid 300341159).

### QA40x, PyQa40x and QA40xPlot
- **QuantAsylum shop.** https://quantasylum.com/ and https://quantasylum.com/products.json, with the QA403 and QA40x software descriptions read in full.
- **PDFs.**
  - https://cdn.shopify.com/s/files/1/1631/5609/files/QA40x_Users_Manual.pdf: all 35 pages read.
  - https://cdn.shopify.com/s/files/1/1631/5609/files/QA403_Product_Sheet_REVH_February_2022.pdf: pages 1–3 read.
- **GitHub API.** /users/QuantAsylum/repos, /repos/QuantAsylum/QA40x/releases (all 83 release notes saved and searched; 1.216 to 1.224 read in full, plus 1.160, 1.164–1.175, 1.198, 1.203 and 1.205), and a search for "QA40xPlot".
- **QA40x README.** https://raw.githubusercontent.com/QuantAsylum/QA40x/master/README.md
- **QA40x wiki clone** (https://github.com/QuantAsylum/QA40x.wiki.git, commit 68ecd60, 2026-03-03).
  - Read in full: Home, _Sidebar, Test-Plugins, Visualizers, Oscilloscope, QA40x-API, Getting-Started, Linux-and-MacOS, User-Windows, Verifying-USB-Connectivity, IMD-Measurements, Amp-Crosstalk, Amp-Frequency-(and-Phase)-Response-Chirp, Frequency-Response-with-Right-Channel-as-Reference, Frequency-Response-with-Long-Path-Delays, Path-Delay, Amp-Dynamics, Triggered-Sweeps, Speaker-Impedance-Testing, MISC-Input-Impedance, MISC-RLC-Measurements, Visualizer-Residual, Visualizer-Wow-and-Flutter, THD-Bargraph-Display, Filter-Explorer, DAC-Linearity and DAC-Output-Impedance.
  - Read in part: RT60, DAC-Measurements-With-a-Notch and Verifying-Calibration-Automatically.
  - Searched only: RLC-Measurements, Measuring-Power-Amps, Verifying-Calibration-Manually, Measuring-Frequency-Response-of-a-PC-ADC, SPKR-THD-versus-Frequency, Rub-and-Buzz, SPKR-Chirp-Compression and Front-Panel-Expansion-Connector.
- **REST client.** https://github.com/QuantAsylum/QA402_REST_TEST (commit 35f872a, 2025-03-25), file Qa402.cs.
- **PyQa40x.** https://github.com/QuantAsylum/PyQa40x (commit b893859): README, LICENSE, setup.py, stream.py, analyzer_params.py, the header of bluetooth.py, and the function index.
- **QA40xPlot.** https://github.com/MZachmann/QA40xPlot (commit 3ca28ff): README, LICENSE, QA40xPlot.csproj, the top of Help/ChangeLog.txt, Help/HelpSummary.html, ViewModels/ImdViewModel.cs, ViewModels/Subs/ThdChannelViewModel.cs, the export code in MainViewModel.cs, and a search of Libraries/SoundUtil.cs.
- **QA40xPlot wiki.** https://github.com/MZachmann/QA40xPlot.wiki.git: Home, Spectrum-Test, Sampling-Parameters, Playing-an-External-Generator, Signals-from-WAV-files, File-Open-and-File-Save, Get,-Load,-and-Save-Test-Results, Snapshots, DUT-Voltage-Modes, Attenuation, Scope-Test, Frequency-Response-Test, Installation and Configurations.
- **Not read:** the in-application REST documentation at http://localhost:9402 and the newer in-application manual.

Helper scripts I wrote (HTML-to-text and PDF render) are in `(helper scripts, not kept)/`. Rendered pages are in `(page renders, not kept)/`.