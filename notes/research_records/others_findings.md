REPORT: other sound-card measurement programs (excluding Visual Analyser, ARTA, Daqarta, REW and Theremino MCA). All pages were read on 2026-12-07.

**How the sources were read**
- Primary sources came first: project sites, repositories read as raw text, and GitHub release metadata. The GitHub REST API was used without authentication and with a generic browser User-Agent. Manuals were downloaded as PDFs and rendered to PNG at 160 dpi.
- Where an official site is gone, I used Internet Archive copies of the official pages. These are marked "(archived primary)".
- Quotes marked "(fetch)" were extracted from the live page by the web-fetch tool. All other quotes come from raw files saved locally and checked by grep.
- No executables or archives were downloaded. Fons Adriaensen's sources are therefore unread, because they exist only as tarballs.
- PyMuPDF is installed only in the user site-packages, so PDF rendering ran with `python -P` (safe path) instead of `-I`. The scripts ran from the scripts folder, with the PDF paths passed as arguments.

==================================================================
## A. OPEN-SOURCE PROGRAMS (priority)
==================================================================

### A1. Friture
- **Identity.** Developer: Timothée Lecomte. Site: https://friture.org. Repository: https://github.com/tlecomte/friture (1143 stars, last push 2026-11-03).
- **Licence: GPL-3.0.**
  - The About text in friture/about.py says: "License is GPLv3."
  - The GitHub API reports GPL-3.0.
  - pyproject.toml carries the classifier "License :: OSI Approved :: GNU General Public License (GPL)".
- **Stack.** Python ≥3.11. The GUI is PyQt6, and each widget has a QML view (`qml_file_name()`). Dependencies are numpy, sounddevice==0.5.5 and rtmixer==0.1.7 (pyproject.toml).
- **Audio API: PortAudio, through python-sounddevice and rtmixer.**
  - friture/audiobackend.py comments: "# python-sounddevice (bindings to PortAudio)" and "# > rtmixer provides nice C ringbuffer on top of sounddevice".
  - Input is an `rtmixer.Recorder` that records all device channels into a C ring buffer, with block size 512.
  - The sample rate is fixed at `SAMPLING_RATE = 48000`. A comment beside it says "the sample rate below should be dynamic, taken from PyAudio/PortAudio".
- **Platforms.** "It works on Windows, macOS and Linux." (friture.org, fetch)
- **Latest version.** v0.54, published 2025-09-14 (GitHub releases/latest).
- **Features.**
  - The site lists a scope, level meters, FFT spectrum, rolling spectrogram, fractional-octave analyser, pitch tracker, delay estimator and generator (sine, pink, white, sweep, burst).
  - The spectrum uses a Hann window and rfft, with exponential time smoothing.
  - "Dual channel" mode plots the channel-2 to channel-1 power ratio in dB (friture/spectrum.py, around lines 140–170). It is magnitude only: no phase, no coherence, no complex transfer function.
  - The delay estimator uses GCC-PHAT (friture/signal/correlation.py, `generalized_cross_correlation`).
  - The sweep generator is exponential (friture/generators/sweep.py), but no sweep deconvolution, THD or IMD measurement exists.
- **Automation.** None found. The only command-line flags are `--python`, `--kcachegrind` and `--no-splash` (friture/analyzer.py).
- **Repository files:**

| Role | Files |
|---|---|
| Capture | friture/audiobackend.py (`open_stream`, ring buffer), friture/audiobuffer.py, friture/ringbuffer.py |
| FFT | friture/audioproc.py |
| Spectrum | friture/spectrum.py |
| Octave analysis | friture/octavefilters.py, friture/filter_design.py |
| Delay | friture/delay_estimator.py, friture/signal/correlation.py |
| Generators | friture/generators/*.py |
| Spectrogram | friture/spectrogram*.py |

### A2. Open Sound Meter (OSM)
- **Identity.** Developer: Pavel Smokotnin. Site: https://opensoundmeter.com. Repository: https://github.com/psmokotnin/osm (394 stars, last push 2025-09-13).
- **Licence: GPL-3.0.**
  - The repository LICENSE and the GitHub API both say GPL-3.0.
  - The v1.5.2 release notes say: "Desktop versions are available for download with a GPL3.0 license."
  - The website says "Free community version" and asks for donations. It also links an EULA, which I did not read. The iPad/iPhone app is sold separately on the App Store.
- **Stack.**
  - The README says "Qt5.15 C++17".
  - The UI is Qt Quick/QML (`QT += qml quick quickcontrols2 core`).
  - Plots render with OpenGL on Windows and Linux and with Metal on Apple platforms (`GRAPH_OPENGL` / `GRAPH_METAL` in OpenSoundMeter.pro; shaders/*).
- **Audio API: its own backends, not PortAudio.**
  - Backends: src/audio/plugins/wasapi.cpp, asioplugin.cpp, coreaudio.cpp, alsa.cpp and audiosession.mm (iOS).
  - ASIO is compiled only when the Steinberg SDK sits next to the source tree. OpenSoundMeter.pro: `exists($$PWD/../asiosdk/*) { DEFINES += USE_ASIO`, with `message("Add ASIO driver Support")`.
  - ALSA is linked with `LIBS += -lasound`.
  - The 1.5.1 release notes list "fix for ASIO drivers". This implies the distributed Windows build has ASIO, but that is my inference.
- **Platforms.** Windows x64 (from Windows 7), macOS Intel and arm64, and Linux x64. iPad is a separate paid app.
- **Latest version.** v1.5.2. The site says: "Current version is v1.5.2. Released on September 17, 2025" (fetch).
- **Features.**
  - The site lists "Real-time spectrum analysis, magnitude and phase response, impulse response, coherence, group delay," (fetch). It also lists spectrogram, SPL/Leq, a generator, virtual sum/difference/averaging and EQ modelling.
- **Methods, from the code:**
  - **Transfer function** (src/source/measurement.cpp, `averaging()`): it is a dual-channel FFT of measurement against reference.
    - Each frame gives magnitude $|A|/|B|$ and the phase difference between the channels.
    - Averaging is either a FIFO or a Bessel low-pass filter. It averages these per-frame ratios rather than cross-spectra.
  - **Impulse response** (src/math/deconvolution.cpp): spectral division $A/B$ with a −140 dB floor, then an inverse FFT.
  - **Coherence** (src/math/coherence.cpp): $\gamma=|\sum G_{rm}|/\sqrt{\sum G_{rr}\sum G_{mm}}$ over a 21-frame FIFO, vectorised with SSE/NEON.
  - **Delay finder**: a $2^{16}$-point deconvolution run every 25 frames.
  - **FFT** (src/math/fouriertransform.cpp): its own radix-2 FFT.
    - It also has an "LFT" log-frequency transform: direct DFT kernels at 24 points per octave over 11 octaves.
    - The window length shrinks geometrically from $2^{16}$ (`prepareLog`/`log`).
  - **Generators** (src/generator/*): pink, white and brown noise, sine, sine sweep, burst, M-noise, music noise, WAV, and an "MLS+" LFSR noise (mlsplus.cpp). The MLS+ noise is only a stimulus; there is no MLS deconvolution.
- **Automation.** There is an internal JSON-over-TCP server plus UDP multicast to 239.255.42.42 on port 49007 (`DEFAULT_PORT = 49007` in src/remote/network.h; also server.cpp and network.cpp). Its messages carry `"api" = "Open Sound Meter"`, and it serves OSM's own remote client. I found no public documentation.
- **Repository files:**

| Role | Files |
|---|---|
| Capture | src/audio/{stream,client,deviceinfo,plugin}.cpp, src/audio/plugins/*, src/inputdevice.cpp |
| Analysis | src/source/measurement.cpp, src/math/{fouriertransform,deconvolution,coherence,averaging,meter,weighting,windowfunction,leq}.cpp |
| Generators | src/generator/*.cpp |
| Remote | src/remote/* |

### A3. Audacity (included only as an audio-I/O example)
- **Identity.** Audacity team. Site: https://www.audacityteam.org. Repository: https://github.com/audacity/audacity. The master branch is Audacity 4; 3.x is on the `audacity3` branch.
- **Licence: GPLv3, with most files GPLv2-or-later.** The README says: "Audacity is open source software licensed GPLv3. Most code files are GPLv2-or-later".
- **Stack.** C++. The Audacity 4 UI is Qt/QML (for example src/preferences/qml/Audacity/Preferences/internal/AsioSection.qml). The au3 libraries still use wxWidgets headers (au3-audio-devices/DeviceManager.cpp includes `<wx/log.h>`).
- **Audio API: PortAudio.**
  - au3/libraries/au3-audio-io/AudioIO.cpp has `#include "portaudio.h"` and calls `Pa_OpenStream`. It builds a `PaWasapiStreamInfo` for WASAPI devices.
  - au3/libraries/au3-audio-devices/DeviceManager.cpp includes `"pa_asio.h"` and `"pa_win_wasapi.h"` on Windows.
  - PortMixer is vendored in thirdparty/portmixer. PortAudio itself is not in the tree; it is pulled in externally, by a mechanism I did not check.
- **Current ASIO status: ASIO is now in the official Windows builds.**
  - Audacity 3.7.9 (released 1 Sep 2026), changelog item #11690: "Enabled ASIO support for the Windows builds, playback and recording device selection is remembered per-host now".
  - Audacity 4.0.0 (GitHub release 2026-09-03): "Official Windows builds include ASIO playback and recording support."
  - Earlier, the manual said: "Licensing restrictions prevent us including ASIO support in released versions of Audacity" (fetch).
  - Likely enabler: Steinberg's press release of 2025-10-15 says "Steinberg's decision to provide GPLv3 licensing for its ASIO technology now allows proprietary and open-source license options to be offered side by side."
- **Latest version.** 4.0.2 (2026-11-02).
- **Useful design note: PortAudio's latency figures cannot be trusted.**
  - docs/portaudio-reported-playback-capture-latency.md describes a loopback experiment.
  - It says: "PortAudio reports these latencies, but experiments showed that they weren't reliable."
  - Example: WASAPI with a 250 ms requested buffer was off by 455 ms.
  - So a measurement program should measure round-trip latency itself by loopback.
- **Automation.** The mod-script-pipe module is present (au3/modules/scripting/mod-script-pipe/PipeServer.cpp, au3/src/commands/ScriptCommandRelay.cpp), along with Nyquist. I did not check whether either is active in 4.x.

### A4. xoscope
- **Identity.** Original author Tim Witham; maintained by Gerhard Schiller since 2014. Site: https://xoscope.sourceforge.net. Code: https://sourceforge.net/p/xoscope/code/ (git).
- **Licence: GPL-2.0.** COPYING reads "GNU GENERAL PUBLIC LICENSE Version 2, June 1991" (fetch). The alsa.c header points only to "README and COPYING" and has no "or later" wording.
- **Stack.** C, with GTK. The site says "Version 2.x is based on GTK+", and version 2.3 moved to GTK3. The UI is defined in xoscope.glade.
- **Audio API.** The site lists "ALSA, ESD, and COMEDI data sources" (fetch). alsa.c uses `snd_pcm_open`, `snd_pcm_hw_params_*` and `snd_pcm_readi`, in stereo, with U8 or S16_LE samples, at 8000/11025/22050/44100 Hz.
- **Platforms.** It "runs exclusively on UN*X and X Windows" (fetch).
- **Latest version.** "2020 Apr 16: Version 2.3 is released". The last commit is 2025-07-18 (display.c).
- **Features.** A two-input oscilloscope with math channels (func.c) including FFT (fft.c), an XY mode (xy.c) and a strip chart. It has no THD or transfer-function measurement.
- **Automation.** None found.
- **Repository files.**
  - Capture: alsa.c, esd.c, comedi.c.
  - Analysis: fft.c, func.c.
  - Display and UI: display.c, xoscope_gtk.c.

### A5. HiFiScan
- **Identity.** Developer: Ewald de Wit. Repository: https://github.com/erdewit/HiFiScan (1040 stars, last push 2023-11-29). Also on PyPI as hifiscan.
- **Licence: BSD-2-Clause** (repository LICENSE, via the GitHub API).
- **Stack.** Python ≥3.8. setup.py `install_requires=['eventkit', 'numpy', 'PyQt6', 'pyqtgraph', 'sounddevice']`.
- **Audio API: PortAudio, through python-sounddevice.** It opens a full-duplex `sd.Stream` with a callback (hifiscan/audio.py).
- **Platforms.** No OS is stated. The README points to equalisers for Linux, Windows and macOS.
- **Latest version.** 1.5.2 (setup.py). The repository has no tags.
- **Features.**
  - It plays a geometric (exponential) chirp and aligns the recording to it by FFT correlation (`findMatch`).
  - The transfer function is a regularised division, $H=YX^*/(|X|^2+10^{-6})$ (`calcH`). It keeps magnitude only and averages over runs.
  - It smooths the response and computes an inverse IR as a correction FIR to export to EQ programs.
  - It has no THD and no reference channel.
- **Automation.** None (GUI only), but the modules can be imported from Python.
- **Repository files.** hifiscan/audio.py (I/O); hifiscan/analyzer.py (`geom_chirp`, `calcH`, `h`, `h_inv`); hifiscan/app.py (GUI); hifiscan/io_.py.

### A6. SonicEval (formerly "Pulsely")
- **Identity.** Developer: Fern Lane (F33RNI). Repository: https://github.com/F33RNI/SonicEval (18 stars, last push 2023-04-07).
- **Licence: AGPL-3.0** (LICENCE file and GitHub sidebar, fetch).
- **Stack.** Python. requirements.txt lists "PyQt5>=5.15.7", "pyqtgraph==0.12.4", scipy and matplotlib.
- **Audio API: PortAudio, through PyAudio.**
  - requirements.txt: "PyAudio>=0.2.12".
  - The README's Linux steps say: "Install portaudio: `sudo apt install portaudio19-dev python3-pyaudio`".
- **Platforms.** Windows and Linux (README build steps).
- **Latest version.** `APP_VERSION = '3.0.0'` (SonicEval.py). No GitHub releases were visible.
- **Features.**
  - Frequency response by sweep or by white noise.
  - "In sweep mode SonicEval also measures THD (total harmonic distortions) with IEEE method in %".
  - THD is computed from FFT peaks of the first 6 harmonics (`SweepHandler.get_thd_rms_ratio`, `THD_HARMONICS_NUM = 6`).
  - It supports a loopback calibration file and exports CSV and PNG.
- **Automation.** None.
- **Repository files.** AudioHandler.py (PyAudio streams and FFT helpers), SweepHandler.py (sweep and THD), NoiseHandler.py, SonicEval.py (GUI), GraphPlot.py.

### A7. MATAA ("Mat's Audio Analyzer")
- **Identity.** Developer: Matthias S. Brennwald. Repository: https://github.com/mbrennwa/mataa (branch `main`, 667 commits). Documentation: https://mbrennwa.github.io/mataa/.
- **Licence: GPL-3.0-or-later.** The README says "MATAA is free software under the GNU General Public License, version 3 or (at your option) any later version" (fetch). LICENSE.txt contains the GPLv3 text.
- **Stack.** A MATLAB / GNU Octave toolbox, not a GUI application.
- **Audio API: PlayRec by default, or the TestTone helper.**
  - mataa_tools/mataa_measure_signal_response.m sets `audio_IO_method = 'PlayRec';`.
  - The alternative helper is `TestTonePA19`, a PortAudio v19 build.
  - On Windows the code asks for `desired_API = 'ASIO';`.
- **Latest version.** No release information was read.
- **Features (mataa_tools):**

| Function | Files |
|---|---|
| Impulse response | mataa_measure_IR.m, mataa_IR_deconvolve.m |
| Harmonic distortion | mataa_measure_HD_farina.m (Farina sweep), mataa_measure_sine_distortion.m, mataa_measure_HD_noise.m, mataa_measure_GedLee.m |
| Impedance | mataa_measure_impedance.m, plus speaker-model fits |
| Multitone | mataa_measure_multitone.m: "One-shot sparse multitone distortion measurement." It records the reference channel in the same take and aligns by cross-correlation. |
| FR utilities | CSD, ETC and FR helpers |

- **Automation.** Scriptable by nature, since it runs in MATLAB/Octave.
- **Repository files.** mataa_tools/mataa_audio_*.m and mataa_measure_signal_response.m (I/O); mataa_measure_*.m and mataa_IR_*.m (analysis). The TestTone/ folder was not opened.

### A8. Fons Adriaensen's Linux tools: Aliki, jaaa, japa, jnoisemeter, jack_delay
- **Identity.** Developer: Fons Adriaensen. Site: https://kokkinizita.linuxaudio.org/linuxaudio/
- **Licences**, as listed on the downloads page:
  - aliki-0.3-0.tar.bz2 "GPL3"
  - jaaa-0.9.2 "GPL"
  - japa-0.9.4 "GPL"
  - jnoisemeter-0.4.1 "GPL"
  - jack_delay-0.4.2 "GPL"
- **Aliki.**
  - The site says it is "an integrated system for Impulse Response measurements, using the logaritmic sweep method developed by Prof. Angelo Farina."
  - The manual (for the 0.1.0 beta; the PDF was created 2011-01-30) gives `-J Use JACK` and `-A Use ALSA` (p. 3).
  - Dependencies: libclthreads, libclalsadrv, libclxclient (X11 GUI), libsndfile and libfftw3f.
  - A negative deconvolution start time shows each harmonic's IR separately (§5, p. 11).
- **jaaa.** "audio signal generator and spectrum analyser designed to make accurate measurements".
- **japa.** A perceptual analyser.
- **jnoisemeter.** Filters A, C and ITU-R 468; detectors RMS, average and 468.
- **jack_delay.** Measures sound-card latency "by phase measurements on a set of tones". The site claims "Accuracy is about 1/1000 of a sample".
- **Not determined.** Release dates are not on the pages. The sources exist only as .tar.bz2 archives, which I did not download under the rules, so no source files were read.

### A9. QuantAsylum QA40x ecosystem (an analyser with a REST API; dedicated USB hardware, not a sound card)
- **QA40x application.** Repository: https://github.com/QuantAsylum/QA40x.
  - Repository description: "Releases (no source) for the QA402 and QA403 Audio Analyzer." So it is closed source.
  - README: "It is free to download and use, but it only works the QA402 and QA403 hardware."
  - The latest production release is 1.224 (2026-10-07). Its asset is setup_QA40x_1.224.exe, so it is a Windows application. Its language and GUI framework were not determined.
  - **REST API** (wiki page "QA40x API", fetch): "The full REST API is available when you load the URL http://localhost:9402 with the QA40x application running."
    - Example endpoints: `GET /Status/Version`, `PUT /Settings/AudioGen/Gen1/On/{freq}/{dBV}`, `PUT /Settings/BufferSize/{samples}`, `POST /Acquisition`, `GET /ThdDb/{lowHz}/{highHz}`, `GET /RmsDbv/...`, `GET /Data/Time/Input`.
    - A sample C# client is QuantAsylum/QA402_REST_TEST.
  - Wiki page titles include chirp frequency response, "Frequency Response with Right Channel as Reference", IMD, path delay, triggered sweeps, RT60 and impedance. I read the titles only.
- **PyQa40x** (official, MIT, "Copyright (c) 2026 QuantAsylum"). Repository: https://github.com/QuantAsylum/PyQa40x. Version 0.2.3 (setup.py); last push 2026-05-27.
  - It is Python and talks to the hardware directly over USB through `libusb1` (src/PyQa40x/stream.py uses `usb1` on EP2 in and out; control.py handles registers and calibration).
  - README: "No intermediate program is needed, as the PyQa40x lib understands how to use the calibration data stored inside the QA40x hardware."
  - Analysis: src/PyQa40x/math_chirp.py `chirp_vp` is an exponential sine sweep (ESS).
    - Its inverse filter is the time-reversed chirp divided by $e^{tR/T}$, where $R=\ln(f_2/f_1)$; the IR comes from `fftconvolve`.
    - Other analysis modules: math_sines.py, fft_processor.py, cross_correlation.py, math_energy.py.
  - Examples: LibTest/PyQa40x_thdn.py, _coherent_averaging.py, _freq_response_with_mask.py.
- **QA40xPlot** (community, MIT). Developer: Mark Zachmann. Repository: https://github.com/MZachmann/QA40xPlot (17 stars, last push 2026-07-29). Version 1.4.6 (csproj); no GitHub releases.
  - README: "The code is based on C#, .NET 9, and WPF (Windows Presentation Foundation)."
  - It talks USB directly through LibUsbDotNet, or "there is a setting to use the REST interface provided by the QA40x factory application."
  - It uses NAudio for external sound-device generators, plus FftSharp and ScottPlot.
  - Tests: spectrum, IMD, scope, frequency response, THD vs frequency, THD vs amplitude, impedance (magnitude and phase), Bode plot, crosstalk.
  - Files:

| Role | Files |
|---|---|
| USB I/O | QA40xPlot/BareMetal/IODevUSB.cs, QaUsb.cs, QaLowUsb.cs |
| REST client | QA40xPlot/BareMetal/IODevREST.cs, QA40xPlot/Libraries/QaREST.cs |
| Analysis | QA40xPlot/BareMetal/QaCompute.cs, Libraries/QAMath.cs, Libraries/FftUtil.cs |
| One file per test | QA40xPlot/Actions/Act*.cs |

- **Seen but not opened:**
  - blurpy/qa40xw (MIT; JavaScript web UI; 2021).
  - GarageDeveloper/qa40x-rs (Apache-2.0; cross-platform app).
  - breedj/qa40x-audio-analyser (C#; no licence detected; QA40xPlot started as a fork of it).
  - dechamps/ASIO401 (unofficial ASIO driver for QA401/402/403; the GitHub licence field is NOASSERTION).
  - QuantAsylum/QA40x_BareMetal (C#; no licence detected).
  - QuantAsylum/Tractor (C# test automation). It has no LICENSE file, so it is not formally open source despite the README wording.

### A10. Small, very new open-source analysers on GitHub
These have little adoption and have not been vetted; they are listed only as code to read.

| Project | Licence | Stack | Audio | Scope | Notes |
|---|---|---|---|---|---|
| RMAA+ (7nebo-kg/rmaa-plus) | GPL-3.0 (LICENSE). README (Russian): "Открытый независимый Windows x64 аудиоанализатор под GPL-3.0-or-later." | Python; numpy, scipy, soundfile | sounddevice==0.5.6 | Windows x64; FR, noise, THD/IMD (GitHub description) | README says it is unrelated to RightMark. Pushed 2026-10-18 |
| DAP Meter (play32bit/dap-meter) | MIT | Python | sounddevice≥0.5 | Windows 10/11. "One-button measurement of a DAP or portable DAC, using a Windows PC and a USB audio interface." FR, distortion, noise, crosstalk; loopback calibration | Pushed 2026-12-05 |
| AudioScope (BerryStudio-Beijing/audioscope) | Apache-2.0 | C11 core with a C++17 app layer, native AppKit/CoreGraphics and Win32/GDI+ (README, Chinese) | Not determined | macOS 12+ arm64, Windows 10/11 | v1.0.0 per badge |

==================================================================
## B. CLOSED-SOURCE PROGRAMS
==================================================================

### B1. Soundcard Oscilloscope (Christian Zeitnitz)
- **Identity and site status.**
  - The current site https://www.zeitnitz.eu/scope_en shows only: "This page is under construction and will be relaunched soon". Wayback snapshots show this placeholder since at least 2025-02-18.
  - The data below come from the official English page as captured 2021-10-19 (archived primary).
- **Licence: free only for private and non-commercial educational use.**
  - "This Software and all previous versions are NO Freeware!"
  - "The use of the software and of the documentation is granted free of charge for private and non-commercial use in educational institutions"
  - Commercial and private-donation licences are sold through shareit. Those pages returned HTTP 502, so the price was not determined.
- **Stack.** "The program has been written in LabView (™ by National Instruments)."
- **Audio API: the author's WaveIO package.**
  - "For the actual Sound I/O part the WaveIO package by the same author has been used."
  - The archived German landing page (2024-12-14) says of WaveIO: "Auch Karten mit ASIO Treibern werden unterstützt." (Cards with ASIO drivers are also supported.)
  - The scope page states input at "44.1kHz and 16 Bit resolution". Which other Windows API WaveIO uses was not determined.
- **Platforms.** "Windows 2000/XP/Vista/7/8/10 (32bit and 64bit)".
- **Latest version.** "scope V1.47". No date is given; its changes are "Fix the Audio Recorder" and "Arduino as an audio source".
- **Features.**
  - A two-channel scope with auto, normal and single-shot triggers.
  - Channel add, subtract and multiply; X-Y mode.
  - FFT spectrum and waterfall; low-, high-, band-pass and band-stop filters; cursors; WAV recorder.
  - A two-channel generator: sine, square, triangle, sawtooth, white/pink/Brownian noise, and formula signals evaluated with muParser.
- **Automation.** None found.

### B2. Spectrum Lab (DL4YHF)
- **Identity.** Site: https://www.qsl.net/dl4yhf/spectra1.html. Manual: https://www.qsl.net/dl4yhf/speclab/index.htm.
- **Licence: freeware, with no commercial licence available.**
  - Manual: "Because this program is freeware, the entire risk of its use is with you."
  - Homepage: "there is no commercial license available for it (neither for the modified OpenWebRX files nor for Spectrum Lab)".
- **Stack.** C++. The revision history says: "being sick of Windows 10, further development of this Borland C++Builder-based project almost came to a halt." FFT filter plug-ins are DLLs written in C.
- **Audio API: Windows multimedia (MME) plus ASIO, and others.**
  - Homepage: "192 kS/second only tested with a few cards, using ASIO drivers and / or standard multimedia driver."
  - Settings page: entries beginning with a number "are standard multimedia drivers (not ASIO)".
  - Manual: "ASIO support was added using the ASIO SDK by Steinberg".
  - It also accepts Audio-I/O DLLs, ExtIO DLLs for SDRs, and audio over UDP or TCP.
- **Platforms.** Windows 98 to Windows 10, and "Linux/WINE".
- **Latest version.** "Current stable version : Spectrum Lab V3.1 b3 (2025-07-26)". The download note still says V3.1 b1, compiled 2025-01.
- **Features.**
  - FFT spectrum and waterfall, including a reassigned spectrogram.
  - A time-domain scope "usable as oscilloscope and phase meter", plus phase and amplitude monitors.
  - A test-signal generator, FFT filters, and SINAD, peak and noise readings.
  - It is oriented to amateur radio. I found no THD, IMD or transfer-function module in the manual index.
- **Automation.**
  - Interpreter commands.
  - "Built-in HTTP server so you can write a (simple) user interface for SpecLab in HTML", with JavaScript access.
  - WM_COPYDATA messages, which the manual marks as deprecated.
  - Audio streams over UDP or TCP.

### B3. RightMark Audio Analyzer (RMAA)
- **Identity.** iXBT.com ("© 2001-2014, iXBT.com"). Site: http://audio.rightmark.org
- **Licence: freeware.**
  - "RMAA 6.4.5 and instruction in English is available for free in the Download section."
  - A commercial RMAA PRO existed. The 6.0 guide says: "Test options can be changed only in RMAA PRO." The PRO price was not found.
- **Stack.** Not determined. It uses Intel IPP ("compiled with new Intel high performance IPP 6.0.1 library").
- **Audio API: MME, WASAPI exclusive, ASIO and Kernel Streaming.**
  - The 6.0 guide shows "[MME] Wave mapper".
  - 6.2.5: "added WinSound multichannel playback device (WASAPI exclusive mode);"
  - 6.3.0: "ASIO device in freeware version!"
  - 6.0.5: "added Kernel Streaming in PRO version".
  - 6.4.5: "Float32LSB ASIO I/O format".
- **Platforms.** Windows.
- **Latest version.** 6.4.5, 21 July 2018.
- **Features.**
  - Tests, from the guide (p. 5): frequency response (multitone), noise level, dynamic range, THD, IMD + noise, stereo crosstalk, IMD + noise (swept frequency), frequency response (swept sine), and THD (set of tones).
  - Added later: impulse/phase response (6.2.0) and polarity (6.0).
  - It has an AES17-like 20 Hz–20 kHz analysis option and produces HTML reports.
- **Automation.** No API. It can generate and analyse test WAV files offline for external devices.

### B4. Multi-Instrument (Virtins Technology)
- **Identity.** Site: https://www.virtins.com/multi-instrument.shtml
- **Licence: commercial, with a 21-day trial.** Prices:

| Edition | Price |
|---|---|
| SC Oscilloscope | $39.95 USD |
| SC Spectrum Analyzer | $59.95 USD |
| SC Signal Generator | $39.95 USD |
| Lite | $79.95 USD |
| Standard | $129.95 USD |
| Pro | $229.95 USD |
| Full Package | $499.95 USD |
| Add-on modules, each | $99.95 |
| USB hardkey | $59.95 |

- **Stack.** Not determined.
- **Audio API: MME, with ASIO only in Pro.**
  - "8/16/24/32 bit Windows compatible sound card (MME/ASIO driver)".
  - The licence table shows Sound Card MME at every level and Sound Card ASIO only at Pro.
  - It also supports NI DAQmx cards and Virtins VT hardware.
- **Platforms.** "Windows XP/VISTA/7/8/10/11, 32 or 64 bit".
- **Latest version.** "3.9 Build 17, Released on July. 23, 2026". The year's digits are split across HTML elements on the page.
- **Features.**
  - The generator offers multitones, MLS, linear/log frequency and amplitude sweeps, and bursts.
  - Measurements include THD, THD+N, SNR, SINAD, ENOB, IMD/DIM, crosstalk and cross-correlation, plus FFT frequency response (Standard and Pro).
  - Pro only: "Transfer function/Impedance Analyzer", "Impulse Response", "Coherence/Non-Coherence", and "Total Non-Coherent Distortion + Noise".
- **Automation.**
  - "ActiveX Automation Server" at every level.
  - "vtDAQ & vtDAO Open Interfaces" with "VC++, VB, VC#, Python, LabVIEWE sample codes".
  - The Device Test Plan add-on ($99.95) runs test sequences.

### B5. SpectraPLUS-SC (Pioneer Hill Software)
- **Identity.** Site: https://www.spectraplus.com
- **Licence: commercial.** "(USA pricing list - all prices subject to change without notice)". A full 30-day trial is offered.

| Edition | Price |
|---|---|
| SC base (SC-A) | $495 |
| SC with 3 options | $695 |
| SC with 6 options | $995 |
| SC with all 10 options | $1295 |
| SC options, each | $200 |
| RT edition | $279 / $579 |
| DT edition | $995 – $2995 |

- **Stack.** Not determined.
- **Audio API: MME or ASIO.**
  - The device-options help lists "Standard Windows Multimedia Driver (MME)" and "Audio Stream Input Output (ASIO)".
  - ASIO arrived in version 5.2 ("ASIO device driver support - better performance on certain hardware").
  - It handles 2 channels, up to 200 kHz depending on hardware.
- **Platforms.** Windows.
- **Latest version.** The change log says "6/4/26 - SpectraPLUS-SC version 5.3.3.5B - release". The download page lists v5.3.3.5.
- **Features.**
  - One composite channel ("Transfer Function, Multichannel average, etc").
  - The transfer-function help note specifies "Dual Channel Spectral Processing: Real Transfer Function Left/Right".
  - Utilities: THD, THD+N vs frequency, IMD, SNR, SINAD, noise figure, delay finder, RT60, Leq, cSEL, and spectrogram/3-D views.
- **Automation.**
  - A macro command processor, and DDE since 5.0.
  - 5.2: "New COM API - object based automation engine!"
  - 5.3.3: "Support for using COM automation API from both a 32 bit and 64 bit clients".
  - Automation samples are offered for Excel, VB, C++ and .NET.

### B6. TrueRTA (True Audio)
- **Identity.** Site: https://www.trueaudio.com/rta_abt1.htm
- **Licence: free basic level, paid upgrades.** "Level 1 is Free and Never Expires!" Level 2 (1/3 octave) $39.95, Level 3 (1/6 octave) $69.95, Level 4 (1/24 octave) $99.95.
- **Stack and audio API.** Not determined. The pages mention only an "Audio Selection Dialog".
- **Platforms.** "TrueRTA is currently at Version 3.5.6 and runs under Windows Vista, 7, 8 and 10."
- **Latest version.** 3.5.6, released 5 May 2014.
- **Features.**
  - RTA up to 1/24 octave, to 50 kHz, at sample rates up to 96 kHz.
  - Generator: sine, square, triangle, sawtooth, impulse, pink and white noise, and a digitally generated sweep.
  - Dual-trace 48 kHz scope; voltmeter and crest-factor meter.
  - "Quick Sweep (Based on a digitally generated chirp)" at Levels 3–4.
- **Automation.** None found.

### B7. HolmImpulse (HOLM Acoustics) — DEAD
- **Site status.** http://www.holmacoustics.com now shows only a hosting placeholder: "This domain is hosted with https://www.webhosting.dk". The data below come from archived primary pages: holmimpulse.php (2021-04-19), ChangeLog.txt (2019-11-18) and LICENSE.txt (2009-06-20).
- **Licence: non-commercial freeware.**
  - "HOLMImpulse is freeware (Non-Commercial) and works with any PC soundcard with no limitations"
  - LICENSE: "free for non-commercial purposes only"
- **Stack.** Not determined.
- **Audio API.** "Seperating MME, DirectSound, ASIO" (change log entry 1.4.0.4, 2009-09-23).
- **Platforms.** "HOLMImpulse 1.4.2.0 (Windows 2000, XP, Vista, 7)", plus an x64 build.
- **Latest version.** 1.4.2.0, 2009-11-12.
- **Features.** Impulse, phase and frequency response, and THD. It used log sweeps and chirps ("High ressult when using logsweep or chirp"). Files were stored in open formats (zip, wav/flac, txt).
- **Automation.** None found. There has been no release since 2009.

### B8. Smaart v9 (Rational Acoustics)
- **Identity.** Store: https://www.rationalacoustics.com/collections/smaart
- **Licence: commercial.** Prices on the store page:

| Edition | Price |
|---|---|
| Smaart Suite (v9) Perpetual | regular $1,299.00 USD (on sale at $1,169.10 when read) |
| Smaart Suite (v9) Subscription | $399.00 USD (term not shown in the page text) |
| Smaart RT Perpetual | $899.00 (sale $809.10) |
| Smaart RT Subscription | $279.00 |

  LE, SPL and RTA editions also exist.
- **Stack.** Not determined.
- **Audio API.** Windows: "ASIO® or WAV/WDM drivers". macOS: "Core Audio drivers" (support article, fetch).
- **Platforms.** "Sound system measurement, optimization and control software for Windows and macOS." Minimum Windows 10 and macOS 10.14.
- **Latest version.** 9.6.4, from the Smaart RT release notes. No release date is shown.
- **Features.**
  - The RT edition is a "multi-engine FFT-based measurement" tool with "RTA, Spectrograph, Transfer Function and Live Impulse Response".
  - The Suite adds Impulse Response and SPL modes.
- **Automation.**
  - "The API framework employs a JSON text command structure" "with communication over a WebSocket connection".
  - "The API is free to use and the Software Development Kit (SDK) is available for free at the discretion of Rational Acoustics." (fetch)
  - Release notes for 9.0.2: "New v9 API SDK available".

### B9. baudline (SigBlips)
- **Identity.** Site: https://www.baudline.com
- **Licence: free closed binary (1.08); 1.09 by subscription.**
  - Version 1.08: "This software is free and it comes with no warranty." "You are not allowed to distribute this software." "You are not allowed to reverse engineer this software."
  - Version 1.09 "is available via a subscription model and site license". The price is not stated.
- **Stack.** Closed source; the language was not determined. The GUI runs on X11 (the requirements list an "X11 server").
- **Audio API: /dev/audio, JACK and Core Audio; ALSA and PulseAudio only in 1.09.**
  - Version 1.08 uses /dev/audio devices, with optional "libjack 0.100". News also mentions "Some JACK and Core Audio bug fixes".
  - Version 1.09 adds "Advanced Linux Sound Architecture (ALSA) driver support" and "Pulse Audio driver support" (news, 2020-12-15).
- **Platforms.** "Baudline only runs on the Linux, FreeBSD, Mac OS X, and the Solaris operating systems."
- **Latest version.** 1.08 (2010-07-21) is the free download. 1.09 was announced on 2019-01-01. The latest news (2022-05-01) adds SDR hardware and Apple M1.
- **Features.** An FFT spectrogram and signal analyser. It is not a THD or transfer-function suite; I did not read its detailed features.
- **Automation.** Command-line options only (`-stdin`, `-stdout`, `-jack`, `-pipeline`, `-session` and others); no API.

### B10. Dead or unreachable, one line
- **WaveSpectra / WaveGene (efu).** The official domain efu.jp.net now redirects to an unrelated gambling domain (observed 2026-12-07). Not researched; the pages were discarded.

==================================================================
## C. SUMMARY TABLE
==================================================================

| Program | Licence | Open source | Language / GUI | Audio API or library | Platforms | Latest version / date |
|---|---|---|---|---|---|---|
| Friture | GPL-3.0 | y | Python / PyQt6 + QML | python-sounddevice + rtmixer (PortAudio) | Win, macOS, Linux | v0.54 / 2025-09-14 |
| Open Sound Meter | GPL-3.0 (desktop) | y | C++17 / Qt 5.15 QML (OpenGL/Metal) | own WASAPI, ASIO (SDK at build), Core Audio, ALSA | Win x64, macOS, Linux (+ paid iPadOS) | v1.5.2 / 2025-09-17 |
| Audacity (I/O example) | GPLv3 (most files GPLv2+) | y | C++ / Qt-QML (4.x), wx in au3 libraries | PortAudio + PortMixer; ASIO in official Win builds | Win, macOS, Linux | 4.0.2 / 2026-11-02 (ASIO since 3.7.9 / 2026-09-01) |
| xoscope | GPL-2.0 | y | C / GTK3 | ALSA, ESD, COMEDI | Unix/X11 (Linux) | 2.3 / 2020-04-16 (commit 2025-07-18) |
| HiFiScan | BSD-2-Clause | y | Python / PyQt6 + pyqtgraph | python-sounddevice (PortAudio) | not stated | 1.5.2 / push 2023-11-29 |
| SonicEval | AGPL-3.0 | y | Python / PyQt5 + pyqtgraph | PyAudio (PortAudio) | Win, Linux | 3.0.0 / push 2023-04-07 |
| MATAA | GPL-3.0-or-later | y | MATLAB/Octave toolbox | PlayRec or TestTone (PortAudio v19); ASIO on Win | where MATLAB/Octave runs | n/d |
| Aliki / jaaa / japa | GPL3 / GPL / GPL | y (tarballs) | C++ / X11 (Aliki per manual); jaaa/japa n/d | JACK or ALSA | Linux | aliki 0.3-0, jaaa 0.9.2, japa 0.9.4 / n/d |
| QA40x app | free, closed | n | n/d | QA402/403 USB hardware; REST at localhost:9402 | Windows | 1.224 / 2026-10-07 |
| PyQa40x | MIT | y | Python | libusb1 (bare-metal QA40x) | OS-independent (classifier) | 0.2.3 / push 2026-05-27 |
| QA40xPlot | MIT | y | C# .NET 9 / WPF + ScottPlot | LibUsbDotNet or QA40x REST; NAudio | Windows | 1.4.6 / push 2026-07-29 |
| Soundcard Oscilloscope | not freeware: free private/non-commercial educational; commercial licence (price n/d) | n | LabVIEW | WaveIO (author's; ASIO supported) | Win 2000–10 | V1.47 / date n/d (site under construction) |
| Spectrum Lab | freeware (no commercial licence) | n | C++ / Borland C++Builder | MME + ASIO; I/O DLLs, ExtIO, UDP/TCP | Win 98–10, Wine | V3.1 b3 / 2025-07-26 |
| RMAA | freeware (PRO existed, price n/d) | n | n/d (Intel IPP) | MME, WASAPI excl., ASIO, KS (PRO) | Windows | 6.4.5 / 2018-07-21 |
| Multi-Instrument | commercial $39.95–$499.95 | n | n/d | MME; ASIO (Pro only) | Win XP–11 | 3.9.17 / 2026-07-23 |
| SpectraPLUS-SC | commercial $495–$1295 | n | n/d | MME, ASIO | Windows | 5.3.3.5B / 2026-06-04 |
| TrueRTA | Level 1 free; $39.95 / $69.95 / $99.95 | n | n/d | n/d | Win Vista–10 | 3.5.6 / 2014-05-05 |
| HolmImpulse (dead) | non-commercial freeware | n | n/d | MME, DirectSound, ASIO | Win 2000–7, x64 | 1.4.2.0 / 2009-11-12 |
| Smaart v9 | commercial (Suite $1,299 perpetual or $399 subscription) | n | n/d | ASIO or WAV/WDM; Core Audio | Win 10+, macOS 10.14+ | 9.6.4 / date n/d |
| baudline | 1.08 free closed binary; 1.09 subscription | n | n/d / X11 | /dev/audio, JACK, Core Audio; ALSA + PulseAudio in 1.09 | Linux, FreeBSD, macOS (X11), Solaris | 1.08 / 2010-07-21; 1.09 subscription |
| RMAA+ (7nebo-kg) | GPL-3.0(-or-later) | y | Python | python-sounddevice | Win x64 | n/d / push 2026-10-18 |
| DAP Meter | MIT | y | Python | python-sounddevice | Win 10/11 | n/d / push 2026-12-05 |
| AudioScope (BerryStudio) | Apache-2.0 | y | C11/C++17, native AppKit / Win32 GDI+ | n/d | macOS 12+ arm64, Win 10/11 | 1.0.0 (badge) |

n/d = not determined.

==================================================================
## D. OPEN-SOURCE CODE FOR THE CORE METHODS
==================================================================

**Exponential sine sweep (Farina): generation and deconvolution**
- **pyfar 0.8.1** (MIT; https://github.com/pyfar/pyfar).
  - pyfar/signals/deterministic.py `exponential_sweep_time` (line 316) cites "Farina, Angelo (2000)". The same file has `exponential_sweep_freq`, `linear_sweep_*` and `linear_perfect_sweep`.
  - pyfar/dsp/dsp.py `deconvolve` (line 1709) and `regularized_spectrum_inversion` (line 892). The references include Müller & Massarani, "Transfer Function Measurement with Sweeps".
- **pyroomacoustics** (MIT, "Copyright (c) 2014-2017 EPFL-LCAV").
  - pyroomacoustics/experimental/measure_ir.py: "Measures an impulse response by playing a sweep and recording it using the sounddevice package."
  - Signals in experimental/signals.py (`exponential_sweep`, `linear_sweep`); deconvolution in experimental/deconvolution.py (`wiener_deconvolve`).
- **PyQa40x** (MIT): src/PyQa40x/math_chirp.py `chirp_vp`, an inverse filter with amplitude compensation, then `fftconvolve`.
- **HiFiScan** (BSD-2-Clause): hifiscan/analyzer.py `geom_chirp`, the regularised `calcH`, and `h_inv`.
- **Aliki** (GPL3, C++, JACK/ALSA, FFTW). Tarball only; not read.
- **Aurora for Audacity** (GPL-3.0). Repository: https://github.com/Aurora-for-Audacity/Aurora-for-Audacity.
  - It is a module version built on libAurora. SineSweepGenerator, Convolver and Acoustical Parameters build and work.
  - The README says it was last compiled "in the summer 2021 with Audacity 2.4.1" and "worked properly only on windows" (fetch).
  - Farina's download folder holds builds up to "3.3.0+ASIO/" (2023-02-11).
- **MATAA** (GPL-3.0-or-later): mataa_measure_HD_farina.m, mataa_measure_IR.m, mataa_IR_deconvolve.m.
- **ITA-Toolbox** (RWTH Aachen, MATLAB). https://www.ita-toolbox.org says it is "published under the original BSD-License" and needs "PortAudio compatible audio drivers for data acquisition (ASIO recommended)" and MATLAB 2014b or newer.
  - Relevant paths, seen only in search results: applications/Measurement/ClassStuff/@itaMSTF/itaMSTF.m and kernel/DSP/Edit/ita_generate_sweep.m.
  - These were not opened, because git.rwth-aachen.de serves a "Making sure you're not a bot!" challenge, which I did not bypass.

**MLS**
- **scipy.signal.max_len_seq** (BSD-3-Clause; scipy/signal/_max_len_seq.py, "Maximum length sequence (MLS) generator").
- **OSM "MLS+"** (GPL-3.0; src/generator/mlsplus.cpp): an LFSR with taps per Stahnke (1973). It is used only as a dual-channel FFT stimulus.
- I verified no open-source fast-Hadamard MLS deconvolution code in the time available.

**Multitone**
- **MATAA** mataa_measure_multitone.m (GPL-3.0-or-later): sparse multitone distortion with IEC phases and a reference channel.
- RMAA and Multi-Instrument offer multitone, but both are closed source.

**THD, THD+N and the notch approach**
- **endolith/waveform_analysis** (MIT, "Copyright (c) 2016"): waveform_analysis/thd.py `THDN()` and `THD()`.
  - It uses an HFT248D flattop window and removes the fundamental in the FFT domain. The code itself carries the comment "TODO: Zeroing FFT bins is bad".
- **harm-analysis** (MIT, 2024; ericsmacedo/harm-analysis): "Python package that measures THD, SNR, SINAD and THD+N from a signal's FFT spectrum."
- **SonicEval** `get_thd_rms_ratio` (AGPL-3.0).
- **scipy.signal.iirnotch / iirpeak / iircomb** (BSD-3; scipy/signal/_filter_design.py, line 5632 onward) as building blocks for a true notch filter.

**Dual-channel transfer function, coherence, delay**
- **OSM** (GPL-3.0): src/source/measurement.cpp, src/math/coherence.cpp, src/math/deconvolution.cpp, and the log-frequency transform in src/math/fouriertransform.cpp.
- **Friture** (GPL-3.0): GCC-PHAT in friture/signal/correlation.py.
- **jack_delay** (GPL): latency from the phase of multiple tones.

**Audio I/O libraries**

| Library | Licence | Notes |
|---|---|---|
| PortAudio | MIT-style ("Permission is hereby granted, free of charge…" plus "non-binding requests") | host APIs include `src/hostapi/asio` |
| python-sounddevice | MIT (© 2015-2025 Matthias Geier) | |
| RtAudio | MIT-style (© 2001-2023 Gary P. Scavone, with an "asked to send the modifications" clause) | |
| miniaudio | "ALTERNATIVE 1 - Public Domain" or "ALTERNATIVE 2 - MIT No Attribution" | |
| Steinberg ASIO SDK | GPLv3 or proprietary since 2025-10-15 | per the Steinberg press release |

==================================================================
## E. UNKNOWNS (not determined)
==================================================================

**Language and GUI frameworks** were not determined for: Multi-Instrument, SpectraPLUS-SC, RMAA, TrueRTA, HolmImpulse, Smaart, baudline, and the QA40x application.

**Prices** not found:
- RMAA PRO.
- The Zeitnitz commercial and private licences (shareit returned HTTP 502).
- baudline 1.09.
- The Smaart subscription term.

**Version dates** not found:
- Smaart 9.6.4.
- Zeitnitz V1.47. Whether 1.47 remained the latest after October 2021 is also unknown, because Wayback 2022–2024 captures show only the landing page.
- Release dates for jaaa, japa and aliki.

**Audio APIs** not determined: TrueRTA; WaveIO apart from its ASIO support; AudioScope.

**Inferences, not checked directly:**
- OSM distributed builds include ASIO. This is inferred from release notes; ASIO needs the SDK at build time.
- Whether Audacity 4.x ships with mod-script-pipe enabled.

**Not read:**
- Source files of Aliki, jaaa and japa (archives only).
- ITA-Toolbox files (blocked by a bot check).
- MATAA's TestTone sources.
- Smaart's IR-mode excitation methods.
- baudline's measurement features in detail.

**Gaps:**
- No open-source fast MLS deconvolution or dedicated multitone library was found, apart from MATAA's multitone code.
- HiFiScan's platforms are not stated.
- Friture shows no release after 0.54, despite repository pushes up to 2026-11.

**Not researched.** These names come from my background knowledge only (unverified background): Electroacoustics Toolbox (Faber Acoustical, macOS), FuzzMeasure (macOS), EASERA and SysTune (AFMG), SoundEasy, Praxis (Liberty Instruments), Dirac, CLIO (needs its own hardware), DSSF3, Sigview, Speaker Workshop.

==================================================================
## F. SOURCES (all read 2026-12-07)
==================================================================

Local base folder: sources/others

PDFs downloaded:
1. Steinberg press release "New ASIO Open-Source License Paves Way for OBS Partnership" (2025-10-15). https://ocl-steinberg-live.steinberg.net/_storage/asset/808575/storage/master/Press%20Release%20-%202025-10-15%20-%20OBS%20Partnership-%20EN.pdf. Local: sources/others/steinberg_press_2025-10-15_ASIO_OBS_EN.pdf (both pages rendered and read).
2. "RMAA 6.0 User's Guide", 14 pages. http://audio.rightmark.org/downloads/RMAA%206.0%20User's%20Guide.pdf. Local: sources/others/RMAA_6.0_Users_Guide.pdf. Read pp. 3 and 5–9; the other pages were located by text search.
3. Aliki manual (for 0.1.0 beta; PDF created 2011-01-30). https://kokkinizita.linuxaudio.org/linuxaudio/downloads/aliki-manual.pdf. Local: sources/others/aliki-manual.pdf. Read pp. 2, 3 and 11.

Renders are in renders-not-kept/others/ (subfolders steinberg, rmaa, aliki).

Web pages and raw files, saved under sources/others/web/:
- **Friture** (folder ...\downloads\web\friture\): https://friture.org/ (fetch); https://github.com/tlecomte/friture (API repo and releases/latest v0.54, files friture_repo.json and friture_rel.json in ...\downloads\web\); raw files pyproject.toml, about.py, analyzer.py, audiobackend.py, audioproc.py, spectrum.py, delay_estimator.py, generators/sweep.py, signal/correlation.py.
- **OSM** (folder ...\downloads\web\osm\): https://opensoundmeter.com/ and https://opensoundmeter.com/en/download (fetch); GitHub API repo and release v1.5.2; raw README.md, OpenSoundMeter.pro, src/audio/plugins/{asioplugin,wasapi,coreaudio,alsa}.cpp, src/math/{fouriertransform,deconvolution,coherence}.cpp, src/source/measurement.cpp, src/remote/{server,network}.cpp and network.h, src/generator/{mlsplus,sinsweep}.cpp, docs/index.md.
- **Audacity** (folder ...\downloads\web\audacity\):
  - Changelog page https://support.audacityteam.org/au3/additional-resources/changelog/audacity-3.7.5-4 (this URL served the "Audacity 3.7.9" page) → changelog_3.7.5-4.html.
  - GitHub API releases (4.0.2, 4.0.1, 4.0.0, 3.7.9, 4.0.0-beta-4) → aud_releases.json.
  - Raw README.md, LICENSE.txt, au3/libraries/au3-audio-io/AudioIO.cpp, au3/libraries/au3-audio-devices/DeviceManager.cpp, docs/portaudio-reported-playback-capture-latency.md.
  - Manual https://manual.audacityteam.org/man/asio_audio_interface.html (fetch; dev manual created 2026-09-02).
- **xoscope**: https://xoscope.sourceforge.net/ (fetch); https://sourceforge.net/p/xoscope/code/ci/master/tree/ (fetch); COPYING?format=raw and alsa.c?format=raw (fetch). The copy of COPYING was not kept.
- **HiFiScan** (folder ...\downloads\web\hifiscan\): GitHub API; raw README.rst, setup.py, requirements.txt, hifiscan/audio.py, hifiscan/analyzer.py.
- **SonicEval** (folder ...\downloads\web\soniceval\): https://github.com/F33RNI/SonicEval (fetch); raw README.md, requirements.txt, AudioHandler.py, SweepHandler.py, SonicEval.py.
- **MATAA** (folder ...\downloads\web\libs\): https://github.com/mbrennwa/mataa and its /tree/main/mataa_tools page (fetch); raw LICENSE.txt, mataa_measure_multitone.m, mataa_measure_signal_response.m, mataa_measure_HD_farina.m.
- **Fons Adriaensen** (folder ...\downloads\web\fons\): https://kokkinizita.linuxaudio.org/linuxaudio/ and .../downloads/index.html.
- **QA40x** (folder ...\downloads\web\qa\):
  - GitHub API: user repositories, QA40x releases (1.224, 2026-10-07), PyQa40x tree, QA40xPlot repo and tree, repository search for QA40x/QA403.
  - Raw QA40x README; PyQa40x README, LICENSE, setup.py, stream.py, control.py, math_chirp.py, wave_chirp.py, math_sines.py; QA40xPlot README and csproj; Tractor README.
  - https://github.com/QuantAsylum/QA40x/wiki and /wiki/QA40x-API (fetch).
- **Zeitnitz** (folder ...\downloads\web\zeitnitz\): live https://www.zeitnitz.eu/ (placeholder); archived primary https://web.archive.org/web/20211019031752id_/https://www.zeitnitz.eu/scms/scope_en?mid=4.01, https://web.archive.org/web/20241214135859id_/https://www.zeitnitz.eu/scms/scope_en, https://web.archive.org/web/20240625225337id_/https://www.zeitnitz.eu/scms/scope_en?mid=4.01, and a 2025-02-18 capture (placeholder).
- **Spectrum Lab** (folder ...\downloads\web\speclab\): https://www.qsl.net/dl4yhf/spectra1.html, /speclab/index.htm, /speclab/settings.htm, /speclab/revision.htm, /speclab/ext_comms.htm, /hamsoft1.html, /AudioIO/index.html.
- **RMAA** (folder ...\downloads\web\rmaa\): http://audio.rightmark.org/index_new.shtml, /products/rmaa.shtml, /download.shtml.
- **Multi-Instrument** (folder ...\downloads\web\virtins\): https://www.virtins.com/multi-instrument.shtml, /downloads.shtml, /order.shtml.
- **SpectraPLUS** (folder ...\downloads\web\spectraplus\): https://www.spectraplus.com/, PricingInfo.htm, FeaturesAndSpecifications.htm, WhatsNew.htm, Downloads.htm, Downloads/SpectraPLUS_SC_ChangeLog.txt (newest entry 6/4/26), SC_help/SpectraPlusSC.html, device_options.htm, transfer_functions.htm, system_requirements.htm.
- **TrueRTA** (folder ...\downloads\web\truerta\): https://www.trueaudio.com/rta_abt1.htm, rta_down.htm, rta_selection_guide.htm, rta_sup1.htm, rta_faq1.htm.
- **HolmImpulse** (folder ...\downloads\web\holm\): live http://www.holmacoustics.com/ (placeholder); archived primary https://web.archive.org/web/20210419174256id_/http://holmacoustics.com/holmimpulse.php, https://web.archive.org/web/20191118114809id_/http://www.holmacoustics.com/downloads/HOLMImpulse/ChangeLog.txt, https://web.archive.org/web/20090620162033id_/http://www.holmacoustics.com:80/downloads/HOLMImpulse/LICENSE.txt.
- **Smaart** (folder ...\downloads\web\smaart\): https://www.rationalacoustics.com/collections/smaart (prices); fetch only: https://support.rationalacoustics.com/support/solutions/articles/150000069188-smaart-rt-release-notes, https://support.rationalacoustics.com/support/solutions/articles/150000092628-minimum-system-requirements-for-smaart, https://www.rationalacoustics.com/pages/integration-with-3rd-party-products.
- **baudline** (folder ...\downloads\web\baudline\): https://www.baudline.com/, download.html, news.html, manual/index.html, manual/input.html.
- **Libraries** (folder ...\downloads\web\libs\): raw pyfar LICENSE, pyproject.toml, signals/deterministic.py, dsp/dsp.py; scipy _max_len_seq.py, _filter_design.py, LICENSE.txt, pyproject.toml; endolith/waveform_analysis README, LICENSE.txt, thd.py; harm-analysis README and LICENSE; pyroomacoustics LICENSE, experimental/measure_ir.py, experimental/signals.py; PortAudio LICENSE.txt and README.md; python-sounddevice LICENSE; RtAudio LICENSE; miniaudio LICENSE; https://www.ita-toolbox.org/ and download.php; http://www.angelofarina.it/Public/Aurora-for-Audacity/ and its readme.txt; https://github.com/Aurora-for-Audacity/Aurora-for-Audacity (fetch).
- **Small projects** (folder ...\downloads\web\ghsearch\): raw README, LICENSE and requirements for 7nebo-kg/rmaa-plus, play32bit/dap-meter, BerryStudio-Beijing/audioscope; GitHub repository-search JSON files.

==================================================================
## G. HELPER SCRIPTS
==================================================================
- scripts_archive/research_helpers/others/html2text.py converts saved HTML into numbered UTF-8 text lines for grepping.
- scripts_archive/research_helpers/others/render_pdf.py renders PDF pages to PNG with PyMuPDF (`python -P render_pdf.py <pdf> <outdir> [first] [last] [dpi]`). It was used at 160 dpi.

**Housekeeping.** I deleted files that turned out to be useless: bot-challenge pages saved while trying to fetch the ITA-Toolbox licence, and the efu.jp.net pages that redirected to an unrelated site.

No observed content contained instructions aimed at me.