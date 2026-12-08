## Survey of four open-source sound-card measurement programs (read on 7 December 2026)

Unless a line says otherwise, every statement below was read at the cited source. Statements marked **(inference)** are my reading of the code and are not stated by the project. Statements marked **(unverified)** could not be confirmed at a source. I ran no downloaded code and installed nothing. The only computation was rendering the Open Sound Meter overview PDF to PNG with PyMuPDF and reading all 75 slides.

The downloads are in `sources/parity/`, with one subfolder each for osm, friture, hifiscan and mataa.

### Source pins used for citations

- **OSM:** `S:` = https://github.com/psmokotnin/osm/blob/v1.5.2/ (fetched through raw.githubusercontent.com at tag v1.5.2).
- **OSM overview PDF:** `OV p.N` = slide N of https://github.com/psmokotnin/osm/releases/download/v1.5/overview.pdf. It is titled "Overview v1.5", has 75 slides, and its metadata gives a creation date of 9 Aug 2025.
- **Friture:** `F:` = https://github.com/tlecomte/friture/blob/v0.54/
- **HiFiScan:** `H:` = https://github.com/erdewit/HiFiScan/blob/master/ (commit 0597626f, 29 Nov 2023).
- **MATAA:** `M:` = https://github.com/mbrennwa/mataa/blob/e3450217eeb6db681ff4cdaa752d791abcf40aa8/ (main branch, 7 Dec 2026).

---

## 1. Open Sound Meter (OSM)

### A. Identity and licence

- **Maker.** Pavel Smokotnin. Since 2025 the program is developed and distributed through Ehrenaudio GmbH in Cologne, which Pavel and Alexandra Smokotnina founded. Source: https://opensoundmeter.com/en/about.
- **Version.**
  - v1.5.2 was published on GitHub on 17 Sep 2025, with assets SetupOpenSoundMeter.exe, Open_Sound_Meter-v1.5.2-x86_64.AppImage, OpenSoundMeter_intel.dmg and OpenSoundMeter_arm.dmg. Sources: GitHub releases API, and https://opensoundmeter.com/en/download, which also names v1.5.2.
  - The README still says "Current version: v1.4.1". Source: S:README.md.
- **Licence.** There are two layers.
  - The GitHub source is GPL-3.0 (GitHub licence API, S:LICENSE).
  - The EULA, "Last updated: 25 September 2026", now covers three desktop editions: "Desktop Community" ("the free desktop version for registered users"), "Pro" (a perpetual licence) and "Pro + Cloud" (a subscription). It says earlier versions released under the GNU GPL remain under that licence. Source: https://opensoundmeter.com/en/eula.
  - The v1.5 overview called the desktop version "pay what you want" (OV p.7). The iPad/iPhone app is paid on the App Store (OV p.2).
- **Activity.**
  - The last commit to the public source is 1e08de23 on 13 Sep 2025 ("change shortcut for estimated delay"). There has been no public source push since then.
  - The repository has 395 stars and 64 open issues.
  - The releases page lists versions from v0.0.1 (12 Sep 2018) to v1.5.2 (https://opensoundmeter.com/en/releases).
  - **(Inference)** Development continues in the company's closed Pro line, and the GitHub source has been frozen since September 2025.

### B. Stack and audio input

- **Language and GUI.**
  - C++17 with Qt 5.15 and QML/Qt Quick. Sources: README "Qt5.15 C++17"; S:OpenSoundMeter.pro has `CONFIG += c++1z` and errors out on Qt older than 5.15.
  - Charts are drawn with OpenGL 3.3 (with an OpenGL 2 fallback) or Metal (S:OpenSoundMeter.pro; v1.0 and v1.1 release notes).
- **Operating systems.** Windows x64 "from 7", macOS "from 10.13", Linux AppImage needing "Glibc 2.29 or above", and iPad/iPhone "from iOS12" (OV p.6).
- **Audio library.** OSM uses its own plugin layer, not PortAudio. S:src/audio/client.cpp `initPlugins()` loads CoreAudio (macOS), AudioSession (iOS), ASIO (only if `USE_ASIO`), WASAPI (Windows) and ALSA (Linux).
- **Windows interfaces.**
  - **WASAPI shared mode only.** S:src/audio/plugins/wasapi.cpp lines 274–278 call `client->Initialize(AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_EVENTCALLBACK | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM, defaultPeriod*10, …)`. The stream is event-driven, IEEE float32, and runs at the mix-format sample rate (lines 241–269).
  - **WASAPI output is capped at 2 channels.** Lines 118–121 read "TODO: FIX it! More than 2 outputs don't work in system".
  - **ASIO** is compiled only when the Steinberg SDK is present at `../asiosdk` (S:OpenSoundMeter.pro lines 345–367 set `USE_ASIO`). The release notes confirm ASIO in the shipped Windows builds (v1.0: "WASAPI and ASIO (Windows)"; v1.5.1 fixed ASIO issues).
  - **There is no MME, DirectSound, WASAPI exclusive or kernel streaming path** (inference from the plugin list).
- **Sample rate.** The user cannot choose it. Each measurement opens the device at its default format (S:src/source/measurement.cpp line 867 calls `deviceInputFormat` and line 872 calls `openInput`).
  - WASAPI uses the mix-format rate (wasapi.cpp line 243).
  - ASIO uses the driver's current rate from `ASIOGetSampleRate` (S:src/audio/plugins/asioplugin.cpp lines 106–111 and 264–265).
  - ALSA tries 48 kHz first and falls back to the device rate, with resampling enabled (S:src/audio/plugins/alsa.cpp lines 100–105 and 282–286).
- **Bit depth.**
  - WASAPI delivers float32 (wasapi.cpp lines 244–268).
  - ASIO converts `ASIOSTInt16LSB`, `Int24LSB`, `Int32LSB`, `Float32LSB` and `Float64LSB` to float. Any other type calls `qFatal("unknown sample type")` (asioplugin.cpp lines 461–478).
  - ALSA uses `SND_PCM_FORMAT_FLOAT_LE` (alsa.cpp line 284).
- **Channels.**
  - ASIO input and output are each limited to 192 channels (asioplugin.cpp lines 120–125).
  - A measurement uses one measurement channel and one reference channel (`m_dataChanel`, `m_referenceChanel` in S:src/meta/metameasurement.cpp).
  - If the reference index is set beyond the available channels, the generator signal is used as the reference through an internal "loop buffer" (S:src/source/measurement.cpp `writeData`, lines 465–513, `forceRef`/`loopSample`). The v1.1 notes call this the "internal loop buffer".
- **Lost-buffer and overflow detection: none.**
  - WASAPI capture checks only `AUDCLNT_BUFFERFLAGS_SILENT`, and silent packets are **skipped, not zero-filled** (wasapi.cpp line 351: `if (!(flags & AUDCLNT_BUFFERFLAGS_SILENT)) endpoint->write(...)`). `AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY` is never tested. **(Inference)** A silent packet therefore drops samples from the time base.
  - ASIO ignores timing; `processBuffers` only checks that `timeInfo.flags` are valid (asioplugin.cpp lines 449–451).
  - ALSA silently calls `snd_pcm_prepare` on `EPIPE` (alsa.cpp lines 318–331).
  - Nothing reports these events to the user.

### C. Features

**C1. Oscilloscope and trace measurements: no oscilloscope.**
- A `Scope` value exists in `enum Type` in S:src/chart/type.h, but S:src/chart/variablechart.cpp has no `case Scope` (its cases are RTA, Magnitude, Phase, Impulse, Step, Coherence, GroupDelay, PhaseDelay, Spectrogram, CrestFactor, Nyquist, Level and SPL/Numeric). **(Inference)** The oscilloscope is not implemented.
- Broadband numeric meters exist instead (S:src/chart/meterplot.cpp `m_typesMap`): RMS, Peak, Crest, THD+N, Time, Leq, Gain and Delay, in dBFS or SPL (OV p.50, 53).
- There is no frequency readout on a trace.
- The experimental "Crest factor" chart is per frequency (OV p.66).

**C2. Spectrum, octave bands, zoom and spectrogram.**
- **Averaged FFT spectrum: yes.**
  - FFT sizes are 2^10 to 2^16, or "LTW", a logarithmic time window with 24 frequencies per octave, each with its own window (S:src/meta/metameasurement.cpp `m_modeMap`; OV p.26–28).
  - Averaging can be off, FIFO with 1–100 frames, or a low-pass filter at ¼, ½ or 1 Hz (OV p.21; `AverageType {Off, LPF, FIFO}`).
  - The default is FFT 2^14 with LPF averaging at 0.25 Hz and a Hann window (metameasurement.cpp constructor).
  - The windows are Rectangular, Hann, Hamming, Flat Top, Blackman Harris, HFT223D and "Exponental" (S:src/math/windowfunction.cpp `WindowFunction::TypeMap`).
- **Fractional-octave bands: partly.** The spectrum view can be shown as line, bars or lines, with ppo 1, 3, 6, 12, 24, 48 or off (S:qml/Plot/RTAProperties.qml lines 163 and 181).
  - The bands are sums of FFT-bin power, Σ|X|², over band edges spaced by 2^(1/ppo). They are not a filter bank (S:src/chart/opengl/rtaseriesrenderer.cpp line 224 `value += module*module`; S:src/chart/frequencybasedserieshelper.cpp `iterate`, lines 27–71).
  - The scale can be dBFS, SPL or phons (RTAProperties.qml line 199).
- **Zoom FFT or analysis at chosen frequencies: no.**
- **Spectrogram: yes**, with a ppo setting and three colour thresholds (OV p.48).

**C3. Frequency counter, voltmeter and sound level meter.**
- **Frequency counter: no.**
- **True-RMS voltmeter: partly.** There is an RMS meter in dBFS or SPL, but no volt units.
- **Sound level meter: yes, but not to IEC 61672.**
  - Weightings are A, B, C and Z (K is commented out) (S:src/math/weighting.cpp `m_curveMap`), and the meters cover all curve × time combinations (S:src/abstract/levelsdata.cpp line 25).
  - Fast and Slow are **rectangular moving windows of 0.125·fs and 1·fs samples** (S:src/math/meter.cpp `setSampleRate`, lines 109–113). **(Inference)** These are not exponential IEC time weightings, and there is no Impulse weighting.
  - Leq is available over 1, 5, 10, 15, 30, 60 or 120 min (S:src/math/leq.cpp `m_timeMap`).
  - SPL equals dBFS + 140 dB (`SPL_OFFSET = 140`, S:src/chart/levelobject.h line 37) plus the user gain.
  - A "94 dB" button sets the gain from the A-weighted Slow level (S:src/source/measurement.cpp `applyAutoGain`; OV p.25).

**C4. Signal generator.**
- **Signals.** S:src/generator/generatorthread.cpp lines 105–113 register PinkNoise, WhiteNoise, SinNoise ("Sin"), SinSweep ("SineSweep"), MusicNoise ("Music-Noise"), BurstNoise ("Burst"), MLSPlus ("MLS+"), BrownNoise and SinBurst.
  - The sweep is exponential (S:src/generator/sinsweep.cpp `sample()`). Its range is 20–20000 Hz and its duration 0.5–60 s (S:qml/GeneratorProperties.qml lines 98–134).
  - The sine runs from 0 to 192000 Hz, and the gain from −140 to 0 dB (GeneratorProperties.qml lines 53–54 and 75–76).
  - MLS+ has a period of exactly 2^16 and is a modified MLS written by the author (S:src/generator/mlsplus.cpp `counter == 65'536`; OV p.19).
  - Music-Noise follows AES75-2023 and works only at 48 or 96 kHz (S:src/generator/musicnoise.cpp; OV p.18).
  - "Burst" is a randomly toggled on/off level (S:src/generator/burstnoise.cpp).
  - The sine burst is 10 cycles with a sin(πn/10) envelope, followed by a pause of f/2 periods, which is 0.5 s (S:src/generator/sinburst.cpp).
- **Output.** The generator can drive several outputs and can invert even channels (OV p.16).
- **WAV playback: no (inference).** A `Wav` generator class exists in S:src/generator/wav.cpp but is not registered.
- **Not offered:** multitone, arbitrary waveform, modulation, a bin-locked tone, dither, and the J-test.

**C5. Distortion: THD+N only, partly.**
- The THD+N meter takes the level after a fixed **1 kHz notch** (Q = 3, with the code comment "AES17-1998 says: 1 to 5") relative to the un-notched reference level, and shows it in % or ‰ (S:src/source/measurement.cpp lines 304–308 and 328–329; S:src/chart/meterplot.cpp `thdnValue`; OV p.52).
- The coherence chart can show "SNR" derived from squared coherence. This is per frequency, from coherence, not a sine SNR (OV p.46; v1.3 notes).
- **Not offered:** harmonic levels, SINAD, ENOB, any intermodulation test, distortion against frequency or level, and crosstalk.

**C6. Frequency and impulse response.**
- **Transfer function against a reference channel with coherence: yes, and this is the core of the program.**
  - It is a dual-channel FFT with any stimulus (S:src/source/measurement.cpp `transform`/`averaging`, lines 515–613).
  - The impulse response comes from frequency-domain division and an inverse FFT, at the same FFT size (S:src/math/deconvolution.cpp `transform`).
  - Views include magnitude, phase, impulse (linear or log, normalisable), step, coherence (normal, squared or SNR), group delay, phase delay, and a Nyquist plot (experimental) (OV p.11, 41–47, 66).
- **Log sweep, MLS+ and noise** are generator signals analysed by the same dual-FFT path. **(Inference)** There is no dedicated sweep-deconvolution or Hadamard MLS engine.
- **Stepped sine: no.**
- **Windows:** yes, through the Windowing source (time or frequency domain, FFT 8–16 or LTW1–3) (S:src/meta/metawindowing.cpp; OV p.36–39).
- **Minimum phase: no** (not found in the sources read).
- **Smoothing:** fractional-octave points per octave are 1–48 on the magnitude chart (S:qml/Plot/MagnitudePlot properties).
- **Decay views:** step response only. There is no waterfall or energy-time curve.
- **Clock-drift correction: no.**
- **Loopback:** yes, either a hardware reference channel or the internal loop buffer.
- **Microphone correction:** described under C8.

**C7. Impedance: partly.**
- The magnitude chart has an "Impedance" mode with a sensor (reference) resistance setting, default 2.6 Ω (S:qml/Plot/MagnitudeProperties.qml lines 143 and 200; S:src/chart/magnitudeplot.cpp line 26).
- The renderer computes **|Z| = R·|H| − R from magnitude only** (S:src/chart/opengl/magnitudeseriesrenderer.cpp lines 97–98). **(Inference)** Phase is ignored, so this is not a complex Z.
- The v1.2 notes mention "impedance mode with interface calibration".
- **Not offered:** L, C, Q or D component values, and Thiele–Small parameters.

**C8. Microphone correction, SPL calibration, room, STI, EQ and directivity.**
- **Microphone correction: yes.** The calibration file has frequency, gain and optional phase columns, separated by tab or comma (S:src/source/measurement.cpp `loadCalibrationFile`, lines 759–799; OV p.22).
- **SPL calibration:** the 94 dB button and the gain offset described under C3.
- **Room parameters (ISO 3382): no. STI: no.**
- **Equaliser design: manual only.** The Equalizer source holds filters, the Filter source offers Butterworth, Linkwitz-Riley and Bessel LPF/HPF, all-pass, peak, high and low shelf, notch and band-pass (S:src/meta/metafilter.cpp lines 23–34), and the filter frequencies can be dragged on the chart (OV p.35). A target trace has 7 frequency-gain points and presets (OV p.62–63). **(Inference)** No automatic EQ fitting.
- **Directivity: no.**

**C9. Physical units, recording, files, automation and testing aids.**
- **Physical units:** SPL only, through the gain offset. There are no volt units.
- **Recording raw audio to disk: no (inference).** No raw recording path was found; only stored spectra and impulse responses can be saved.
- **Offline analysis:** the program imports TXT or CSV frequency data and impulse responses as CSV or WAV (S:src/sourcelist.cpp `import`, lines 416–449). The WAV reader accepts PCM 16, 24 and 32-bit and float (S:src/common/wavfile.cpp).
- **Export:** a stored measurement can be saved as osm, cal, txt, csv, frd or wav (S:qml/source/StoredProperties.qml line 128; S:src/source/stored.cpp lines 143–321).
  - The "cal" export is averaged into 1/12-octave bands and keeps only bins with coherence above 0.97 (stored.cpp lines 161–224).
  - The wav export is the impulse response as 32-bit float.
  - Any chart can be saved as PNG (OV p.40).
- **Automation:** the "Remote API" (C10). There is no scripting language.
- **Simulated input: no. Uncertainty estimates: coherence only. Pulse-height spectrum: no.**

**C10. Other features that matter for a measurement program.**
- **Delay finder.** A separate 2^16-point deconvolution is run every 25 transforms (S:src/source/measurement.cpp lines 87 and 545–548). Delays above N/2 are reported as negative (lines 730–743). **(Inference)** At 48 kHz this gives about ±0.68 s. A button shows the estimate and applies it (OV p.23).
- **Math source.** Operations are Summation, Subtract, Avg, Min, Max, Diff and Apply, in Vector, Polar, dB or Power mode, over 2–10 sources (S:src/source/union.h lines 41–42; OV p.33).
- **Stores.** A stored measurement can be adjusted offline for gain, delay, polarity and inverse magnitude, and can be forced to 100 % coherence (OV p.29–32).
- **Other sources and charts:** groups; the Standard line source (Weighting A, B or C, equal-loudness contour, flat) (S:src/source/standardline.cpp lines 22–26); a Level chart (RMS or Leq, SPL or dBFS, weighting, Fast or Slow); numeric tiles; and a wavelength calculator (OV p.49–54).
- **Input filters:** Z, A, C, 1 kHz notch, 100 Hz BPF and 200 Hz LPF (`m_inputFilterMap` in metameasurement.cpp).
- **Housekeeping:** autosave, an update check, and the data path `C:/Users/{USERNAME}/AppData/Local/opensoundmeter` (OV p.68, 71–72).

### D. Automation and data formats

- **Project file:** `.osm` JSON for projects and stores (S:src/source/stored.cpp `save` writes `{"type":"stored","data":…}`).
- **Exports:** `.cal`, TXT (header "Created with Open Sound Meter"), CSV, FRD and WAV, as listed under C9.
- **Remote API.**
  - Discovery is by UDP multicast to **239.255.42.42 on port 49007** (S:src/remote/network.cpp line 25; S:src/remote/network.h line 37 `DEFAULT_PORT = 49007`).
  - Requests go over TCP on port 49007 as compact JSON carrying `api: "Open Sound Meter"` and a version.
  - The messages are `requestChanged`, `update`, `requestData` and `command` (S:src/remote/server.cpp lines 241, 312, 376 and 420).
  - `requestData` returns `ftdata` rows of [frequency, module, magnitudeRaw, phase, coherence] and `timeData` rows of [time, impulse value] (lines 376–417).
  - The generator can also be controlled remotely (v1.4 notes; OV p.55–60).

---

## 2. Friture

### A. Identity and licence

- **Maker.** Timothée Lecomte (S:pyproject.toml authors; F:README.rst).
- **Version.** v0.54, with `__releasedate__ = "2025-09-14"` (F:friture/__init__.py). GitHub release v0.54 was published on 14 Sep 2025 with an .msi, a .dmg and an .AppImage.
- **Licence.** GPL-3.0. Sources: F:COPYING.txt; the source headers say "GNU General Public License version 3"; GitHub API.
- **Activity.**
  - The master branch is ahead of v0.54. In August 2026 it removed Cython, modernised the AppImage, switched to MSIX on Windows, moved to create-dmg on macOS, and added smoke tests.
  - The last master commit is 0c6a787a on 11 Aug 2026, a dependency bump. pushed_at is 2026-11-03.
  - The repository has 1143 stars and 101 open issues.
  - **(Inference)** The master changes are build infrastructure, plus a new `theme_manager.py`; I compared the master and v0.54 file trees, and no analysis widgets were added.

### B. Stack and audio input

- **Language and GUI.**
  - Python with PyQt5 5.15.11 and QML. v0.54 also uses Cython extensions; master replaced them with pure Python.
  - Dependencies are numpy 2.3.2, sounddevice 0.5.2, rtmixer 0.1.7 and platformdirs (F:pyproject.toml).
- **Operating systems.** Windows (direct installer, plus a Microsoft Store listing), macOS (Friture.app, not notarized), Linux (AppImage), and PyPI. Source: https://friture.org/download.html. The version field on that page is an unfilled template placeholder.
- **Audio library.** PortAudio through python-sounddevice and rtmixer.
  - Capture uses `rtmixer.Recorder(device, channels=max_input_channels, blocksize=512, samplerate=48000)` into a 3-second ring buffer (F:friture/audiobackend.py lines 327–344).
  - Playback uses `sounddevice.OutputStream(..., dtype=int16)` (lines 375–384).
- **Windows interfaces.**
  - Every input device of every host API is listed, with the API name shown (audiobackend.py `get_readable_devices_list`).
  - python-sounddevice on Windows ships "two PortAudio DLLs, with and without ASIO support" and loads the non-ASIO one unless `SD_ENABLE_ASIO` is set before import (https://python-sounddevice.readthedocs.io/en/0.5.2/installation.html).
  - The non-ASIO DLL includes "MME, DirectSound, WDM/KS and WASAPI" (https://github.com/spatialaudio/portaudio-binaries README).
  - Friture never sets `SD_ENABLE_ASIO`, and it opens every stream with `extra_settings=None`. A grep of v0.54 found no ASIO, WASAPI or exclusive setting.
  - **(Inference)** Friture therefore reaches MME, DirectSound, WDM-KS and WASAPI in shared mode only, with no ASIO and no WASAPI exclusive mode. The PyInstaller hook bundles every `libportaudio*.*` file (F:installer/pyinstaller-hooks/hook-sounddevice.py), but the ASIO DLL is not loaded.
- **Sample rate.** Fixed at **48000 Hz** (audiobackend.py line 30 `SAMPLING_RATE = 48000`, with the comment "should be dynamic"). At start-up the program only logs which of 22050, 44100, 48000 and 96000 Hz the device accepts (lines 355–372).
- **Bit depth.** Input is float32, read through the ring buffer (line 442). Generator output is int16 (lines 383 and 238–240 of F:friture/generator.py).
- **Channels.** All device channels are recorded. One channel is analysed, or two in "duo" mode, which selects a first and a second channel (audiobackend.py lines 463–473).
- **Lost buffers: yes, counted.**
  - audiobackend.py lines 476–481 read `input_overflows = self.action.stats.input_overflows`, then `self.logger.info("Stream overflow!")` and `self.underflow.emit()`.
  - The count is shown as "Number of overflowed inputs (XRUNs): %d" (F:friture/statisticswidget.py lines 65–69).
  - A warning is logged when the ring buffer lags the stream time (audiobackend.py lines 460–461).
  - **(Inference)** The overflow flag does not invalidate any analysis: `AudioBuffer.handle_new_data` ignores its `status` argument (F:friture/audiobuffer.py lines 56–60).

### C. Features

**C1. Oscilloscope: yes, with a simple fixed trigger.**
- It triggers on a rising edge at 2/3 of the maximum of channel 1, centred on the screen (F:friture/scope.py `Scope_Widget.handle_new_data`).
- The time range is 0.1–1000 ms, default 50 ms (scope.py `Scope_Settings_Dialog`).
- It shows two traces in duo mode.
- **No measurements on the trace.**

**C2. Spectrum, octave bands, zoom and spectrogram.**
- **Averaged FFT spectrum: partly.**
  - The **Hann window is the only window** (F:friture/audioproc.py `update_window`).
  - FFT sizes run from 32 to 16384 points, default 8192 (F:friture/spectrum_settings.py lines 61–70).
  - Frames overlap by 75 % (F:friture/spectrum.py line 66).
  - Averaging is exponential, with a "response time" of 25 ms (Impulse), 125 ms (Fast), 300 ms, 1 s (Slow) or 5 s (Very Slow) (spectrum_settings.py lines 121–125).
  - Peak-hold markers are shown, and a label gives the frequency of the global maximum (https://friture.org/features.html "Spectrum widget").
  - The weighting can be None, A, B or C (lines 113–116).
  - The frequency axis can be Linear, Logarithmic, Octave, Mel or ERB (F:friture/plotting/frequency_scales.py `NAME`).
- **Fractional-octave bands: yes, as a filter bank.**
  - The bands per octave can be 1, 3, 6, 12 or 24, default 3 (F:friture/octavespectrum_settings.py lines 49–53).
  - The filters are second-order elliptic IIR band-passes (0.5 dB passband ripple, 50 dB stopband) applied after decimation by an elliptic low-pass designed with `iirdesign(0.48, 0.50, 0.05, 70)` (F:friture/filter_design.py `octave_filters`, `generate_filters_params`; friture.org/features.html "Octave Spectrum widget").
- **Zoom FFT: no.** Only the display limits can be changed.
- **Spectrogram: yes.** It is a rolling 2D display with FFT sizes 32–16384 and a default time range of 10 s (F:friture/spectrogram_settings.py).

**C3. Frequency counter, voltmeter and sound level meter.**
- **Frequency counter: partly.** The spectrum labels the frequency of the maximum, and the pitch tracker follows the fundamental.
- **RMS voltmeter: partly.** The Levels widget shows peak (25 ms) and RMS (300 ms, exponential) in **dBFS only** (F:friture/levels.py; features.html "Level widget").
- **Sound level meter: no.** There is no calibration and no SPL; the A, B and C weightings apply only to the spectrum displays.

**C4. Signal generator.**
- **Sine.** Default 440 Hz, with phase-continuous frequency changes (F:friture/generators/sine.py).
- **White and pink noise.** Pink noise uses a 13-stage repeated-random algorithm (F:friture/generators/pink.py).
- **Log sweep.** Start default 20 Hz, stop default 22000 Hz, period 0.01–60 s. The period is rounded to an integer number of cycles, and new parameters take effect at the next waveform maximum (F:friture/generators/sweep.py; SweepSettings.qml).
- **"Burst".** A single-sample pulse repeated every 0.01–60 s, default 1 s (F:friture/generators/burst.py; BurstSettings.qml lines 21–22).
- **Output.** The same int16 data goes to all output channels, with a 3 ms ramp (F:friture/generator.py lines 36 and 233–240).
- **Not offered:** amplitude control (inference; none found in the generator Python or QML), multitone, MLS, arbitrary waveform, modulation, a bin-locked tone, and dither.

**C5. Distortion: no** THD, THD+N, SNR or intermodulation of any kind.

**C6. Frequency and impulse response: partly.**
- "Dual-channel" spectrum mode plots `log(ch2) − log(ch1)`, which is a magnitude ratio only (F:friture/spectrum.py lines 168–169).
- **Not offered:** phase, coherence, impulse response, log-sweep deconvolution, MLS, smoothing, decay views, and loopback calibration.

**C7. Impedance: no.**

**C8. Microphone correction, room, STI, EQ and directivity: no.**
- The documentation's "Equalize the response of a hall" procedure uses the octave spectrum by eye (F:doc/index.rst).

**C9. Units, recording, files and automation.**
- **Physical units: no.**
- **Recording to disk: no.** The playback module keeps an in-memory history, default 30 s and adjustable, that can be replayed (F:friture/playback/player.py `DEFAULT_HISTORY_LENGTH_S = 30`).
- **Import, export and file I/O: none.** A grep for wav, csv, export and save found only debug `numpy.save` comments.
- **Automation: no.** The command line takes only `--python`, `--kcachegrind` and `--no-splash` (F:friture/analyzer.py lines 388–403).
- **Simulated input, uncertainty and pulse-height spectrum: no.**

**C10. Other features.**
- **Delay estimator.**
  - It uses generalised cross-correlation with PHAT weighting (F:friture/signal/correlation.py line 40), on signals decimated by 2^2 (F:friture/delay_estimator.py line 53).
  - It smooths the correlation exponentially with α = 0.3 and shows a confidence value.
  - The delay range is 0.1–1000 s, default 1 s (lines 222–230).
  - It reports the delay in ms and in metres with c = 340 m/s (line 168), and the polarity as "In-phase" or "Reversed phase" (lines 183–186).
  - It needs two-channel mode (F:doc/index.rst "Measure a delay, align audio sources").
- **Pitch tracker.** A harmonic product spectrum over 3 harmonics with a minimum-dB gate (F:friture/pitch_tracker.py `estimate_pitch`).
- **Long-time levels.** An RMS history in dBFS. The response time is up to 20 s (default 20 s) and the time span up to 3600 s (default 600 s) (F:friture/longlevels_settings.py).
- **XRUN statistics widget**, as described under B.
- **Dockable layout**, saved in QSettings.

### D. Automation and data formats

- There are no data files. Settings and the dock layout persist through `QtCore.QSettings("Friture","Friture")` (F:friture/analyzer.py lines 246–304).
- Logs go to the platformdirs user log directory.

---

## 3. HiFiScan

### A. Identity and licence

- **Maker.** Ewald de Wit (F:README.rst "Disclaimer"; setup.py).
- **Version.** 1.5.2, uploaded to PyPI on 29 Nov 2023. Earlier versions run from 1.0.0 on 11 Sep 2022 to 1.5.1 on 29 Nov 2023 (PyPI JSON API). There are no GitHub releases or tags.
- **Licence.** BSD-2-Clause (GitHub; H:LICENSE). setup.py says "BSD", and the README says "simplified BSD license".
- **Activity.** **Archived.** The GitHub page says "This repository was archived by the owner on Mar 6, 2024. It is now read-only." The last commit is 0597626f on 29 Nov 2023. The repository has 1040 stars and 1 open issue.

### B. Stack and audio input

- **Language and GUI.** Python 3.8 or later, PyQt6 with pyqtgraph, numpy, sounddevice and eventkit. numba is optional (H:setup.py; H:requirements.txt; H:hifiscan/analyzer.py lines 9–13).
- **Installation.** `pip install -U hifiscan`, then run `hifiscan`. There are no binaries (H:README.rst "Installation").
- **Operating systems.** Any platform with Python and PyQt6. The classifiers list Python 3.8–3.12. The README mentions EasyEffects (Linux), Equalizer APO and Peace (Windows), and eqMac (macOS) as the equalizers that apply its filters.
- **Audio library.** PortAudio through sounddevice: `sd.Stream(channels=(1, 2), samplerate=rate, callback=self._onStream)`. This opens one input channel and two output channels on the **default device**, with no device argument and the default dtype, which is float32 (H:hifiscan/audio.py lines 24–29). **The GUI has no device selector** (H:hifiscan/app.py; a grep for "device" finds only `resetAudio`).
- **Windows interfaces.** **(Inference)** HiFiScan uses whatever PortAudio default device the non-ASIO sounddevice DLL provides, so one of MME, DirectSound, WDM-KS or WASAPI shared. **(Unverified)** Which of these PortAudio picks as its default host API on Windows is not stated at any source I read. There is no ASIO and no exclusive mode.
- **Sample rates.** 8000, 11025, 16000, 22050, 44100, 48000, 88200, 96000, 176400, 192000, 352800 or 384000 Hz, chosen from a list. The default is the device default, or 48000 Hz if that is not in the list (H:hifiscan/app.py lines 20–22 and 94–105).
- **Bit depth.** Float32 for capture (`array.array('f')`, audio.py lines 70–78).
- **Lost buffers: not detected.** The callback ignores PortAudio's status: `def _onStream(self, in_data, out_data, frames, _time, _status)` (audio.py line 41).

### C. Features

**C1. Oscilloscope: no.**

**C2. Spectrum: no live FFT analyser.**
- The "spectrum" is the swept response with frequency-proportional smoothing from 0 to 30, default 15. The smoothing is a double-pass exponential average with weight 1/(1 + 2^(s/2−15)·f) (H:hifiscan/analyzer.py `smooth`, lines 385–402).
- **Not offered:** a choice of windows, fractional-octave bands, zoom, and a spectrogram.

**C3. Frequency counter, voltmeter and sound level meter: no.**

**C4. Signal generator: partly.**
- The GUI plays only a geometric (log) chirp. Low and High are 5–40000 Hz (default 20 and 20000 Hz), the duration is 0.1–30 s (default 1 s), the amplitude 0–100 % (default 40 %), and the channel Stereo, Left or Right (H:hifiscan/app.py `spectrumWidget`).
- The chirp is trimmed to an integer number of cycles (H:hifiscan/analyzer.py `geom_chirp`, lines 343–358).
- `linear_chirp` and `tone` exist in the Python API only (lines 333–340 and 361–369).

**C5. Distortion: no.**

**C6. Frequency and impulse response: partly.**
- **Log-sweep measurement: yes.** The chirp is found in the recording by FFT cross-correlation (`findMatch`, lines 118–136; a 0.1 s maximum-delay pad and a 1 s timeout, lines 54–55).
- The transfer function is a regularised division, `H = Y·conj(X)/(|X|²+1e-6)`, **followed by `H = np.abs(H)`** (`calcH`, lines 188–199). **(Inference)** Phase is discarded, so the "impulse response" from `h()` is the zero-phase inverse FFT of the averaged |H| (lines 220–226), not the true response.
- Repeated measurements are averaged in |H| (`sumH`/`numMeasurements`).
- **Not offered:** a reference channel, coherence, stepped sine, a noise stimulus, MLS, minimum phase, group delay, decay views, clock-drift correction, and loopback calibration.

**C7. Impedance: no.**

**C8. Microphone correction and equaliser design.**
- **Microphone correction: yes.** The text file has a frequency and a dB value per line, separated by comma or space, and is interpolated on a log-frequency axis (H:hifiscan/io_.py `read_correction`; analyzer.py `interpolateCorrection`; README "HiFi Stereo").
- **Target curve: yes** (README "Using a target curve").
- **Equaliser (correction-filter) design: yes, and this is the main purpose of the program.**
  - `h_inv(secs, dbRange, kaiserBeta, smoothing, causality)` builds an inverse FIR filter. It limits the boost from the top by `dbRange`, applies a Kaiser taper, and allows causality from 0 (linear phase) to 1 (minimum phase) through a homomorphic transform (analyzer.py lines 242–289 and 418 onward).
  - The GUI controls are Duration 1–1000 ms (default 50), Range 0–100 dB (default 24), Tapering 0–100 (default 5), Smoothing 0–30 (default 15), Causality 0–100 % (default 0), and Use "Stored measurements" or "Last measurement" (app.py `irWidget`).
  - The README says the correction "works by attenuation only".
- **Not offered:** SPL calibration, room parameters, STI, and directivity.

**C9. Units, recording, files and automation.**
- **Physical units: no.**
- **Recording to disk: no.**
- **Offline analysis:** only of IR WAV files in the two tools described under C10.
- **Export.**
  - The inverse impulse response is written as a stereo WAV named `IR_{ms}ms_{db}dB_{beta}t_{smoothing}s_{causality}c.wav` (app.py `saveIR`, lines 167–189). The writer uses int32 by default (io_.py `write_wav`; widths 1–4 bytes supported).
  - A PNG screenshot can be saved.
- **Measurements:** saved and loaded as **Python pickle** of the Analyzer object, with "Load", "Load and Store" and "Save" (app.py lines 583–632).
- **Automation.** A Python API used in a Jupyter notebook (H:chirp.ipynb, whose cells call `hifi.Audio()`, `hifi.Analyzer(...)`, `findMatch`, `h_inv`, `write_wav`). README: "All functionality is also available for interactive use in this Jupyter notebook."
- **Simulated input, uncertainty and pulse-height spectrum: no.**

**C10. Other features.**
- "Tools…" offers "Convert L + R to Stereo" and "Change IR causality", which acts on existing WAV impulse responses (app.py lines 359–470 and 496–497).
- Stored measurements are averaged, and the corrected spectrum is previewed (`correctedSpectrum`).

### D. Automation and data formats

- **Data files:** pickle for measurements, WAV for impulse responses, plain text (frequency and dB) for corrections, and PNG screenshots.
- **Scripting:** through the Python API, as described under C9.

---

## 4. MATAA (Mat's Audio Analyser)

### A. Identity and licence

- **Maker.** Matthias S. Brennwald (M:README.txt).
- **Current home.** https://github.com/mbrennwa/mataa, with the manual at https://mataa.readthedocs.io (M:README.txt).
  - **github.com/mataa-project does not exist.** Both https://github.com/mataa-project and the GitHub organisation API return 404.
  - SourceForge says "MATAA was removed from SourceForge" and lists "GNU General Public License version 2.0 (GPLv2)", status Beta, last update 2016-01-01 (https://sourceforge.net/projects/mataa/).
- **Version.** There are **no versioned releases**. The only tag is `texi-manual-final`.
- **Activity.** **Very active.** More than 100 commits since 3 Dec 2026, and the latest is e3450217 on 7 Dec 2026 ("mataa_audio_reserve: keep the reservation after 'clear all'…"). The repository has 56 stars and 11 open issues. The function headers are changing daily, so every citation here is pinned to e3450217.
- **Licence.** GPL-3.0-or-later (M:README.txt; the `SPDX-License-Identifier: GPL-3.0-or-later` lines in the m-files; GitHub API).
- **Platform statement, which contradicts the brief's "MATLAB/Octave".**
  - "MATAA is developed with Octave; MATLAB is not supported." Developed and tested on Linux with Octave 11.3; the tests pass with Octave 8.4 and 9.4. "Support for macOS and Windows has been contributed by other users and is less well tested." (M:docs/manual/installation.rst, section "Octave")
  - The older SourceForge listing describes it as "based on Matlab or GNU Octave".
- **Old manual.** https://mbrennwa.github.io/mataa/documentation/MATAA_manual.pdf now returns 404. The Internet Archive availability API reported no snapshot, and the CDX API answered "Temporarily Offline" at query time. The current manual is the readthedocs site and M:docs/.

### B. Stack and audio input

- **Language and GUI.** GNU Octave functions with no GUI. Plots are made with Octave figures.
- **Audio library.** The default is **PlayRec**, a MEX/Octave extension on PortAudio, from https://github.com/mbrennwa/playrec. It should be compiled against PortAudio `pa_stable_v190700_20210406` ("newer PortAudio versions may cause trouble") (M:docs/manual/installation.rst, "Sound card access: PlayRec"). The legacy route is TestTone/TestDevices, which exchanges ASCII files (M:docs/manual/testtone.rst).
- **Linux specifics.** Use direct ALSA `hw:` devices, not the sound server; MATAA reserves the card from PipeWire with `pw-reserve` (M:mataa_tools/mataa_audio_reserve.m; installation.rst).
- **Windows interfaces.**
  - "Compiling PlayRec automatically works on Linux only. On macOS and Windows, compile PlayRec as described in its repository" (installation.rst; issue #101).
  - The PlayRec README says it can "access the soundcard via different host API including ASIO, WMME and DirectSound under Windows" (https://github.com/mbrennwa/playrec README.md). **(Inference)** Which host APIs are present depends on how the user builds PortAudio.
  - The legacy TestTone Windows binaries "only work with ASIO drivers (WMME and DirectSound are not supported)" (testtone.rst).
  - Many tests print "skipped on Windows" (for example M:tests/mataa_test_measure_signal_response.m line 41).
- **Sample rates.** `mataa_audio_info` tests full-duplex opening at 8000, 9600, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000, 88200, 96000, 176400, 192000, 352800 and 384000 Hz (M:mataa_tools/mataa_audio_info.m line 8).
- **Bit depth.** PlayRec opens PortAudio with `paFloat32` for input and output (playrec src/pa_dll_playrec.c lines 2403 and 2412). TestTone also uses `paFloat32` (M:TestTone/source/TestTonePA19.c line 44).
- **Channels.** Any number, through PlayRec. The defaults are `channel_DUT = 1` and `channel_REF = 2` (M:mataa_tools/mataa_settings.m `__defaults`). There is an `interchannel_delay` correction (M:docs/manual/setup.rst "Interchannel delay").
- **Lost buffers: partly.**
  - PlayRec counts skipped samples when PortAudio reports `paInputOverflow`, `paInputUnderflow`, `paOutputUnderflow` or `paOutputOverflow` (pa_dll_playrec.c lines 1510–1531, `getSkippedSampleCount`).
  - MATAA checks this count **only in the live spectrum analyser** (M:mataa_tools/mataa_spectrum_analyser.m lines 148–152: `fprintf('%d samples skipped!\n', playrec('getSkippedSampleCount'))`).
  - `mataa_measure_signal_response`, which drives all measurements, has only a timeout (lines 409–417) and a clipping check (lines 437–444). **(Inference)** Xruns during a measurement go unreported.

### C. Features

All entries cite the m-file help headers in M:mataa_tools/ unless stated.

**C1. Oscilloscope and trace measurements.**
- **Oscilloscope: partly.** `mataa_spectrum_analyser` shows the last recorded block as a time trace above the live spectrum, without a trigger.
- **Trace measurements:** none dedicated.

**C2. Spectrum, octave bands, zoom and spectrogram.**
- **Averaged FFT spectrum: yes.**
  - `mataa_spectrum_analyser(chan_in, fs, N_len, N_avg, cal, T)` uses a Hann window corrected for coherent gain. N_len is 4096 by default, overlap is 50 %, and N_avg is a power average. The output is calibrated in dB-V or dB-SPL when calibration data are given; otherwise in dB-FS (AES17).
  - The one-shot sine analyses (`mataa_measure_sine_distortion`, `mataa_measure_HD_noise`) accept any window from `mataa_signal_window`: rectangular, gauss, sine/cosine, Hamming, Hann, Bartlett, Blackman, flattop (SRS), Kaiser, Bingham, plus "_half" variants.
- **Fractional-octave bands: smoothing only.** `mataa_FR_smooth` smooths in octave bands and `mataa_FR_smooth_erb` in ERB bands. The multitone result reports 1/6-octave band powers.
- **Analysis at chosen frequencies: yes, with zoom FFT: no.** `mataa_measure_sine_distortion(fi,…)` plays one or more tones fi and returns the spectrum.
- **Spectrogram: yes, offline.** `mataa_signal_spectrogram` uses a Hann window with coherent-gain correction.

**C3. Frequency counter, voltmeter and sound level meter.**
- **Frequency counter: no.**
- **True-RMS voltmeter: partly.** RMS levels come out of the spectrum analyser and level analyses in V or Pa.
- **Sound level meter with A, C and Z weighting: no.** No weighting filters were found.

**C4. Signal generator: yes.**
- `mataa_signal_generator` offers white, pink, MLS (2^n−1), sine, cosine, log sweep, linear sweep, smooth-faded sweeps, a stepped-sine sweep of Blackman-shaped bursts, square, sawtooth, triangle, dirac, zero, and a **sparse multitone**.
  - The multitone spacing is octave or `phi12r`, the shaping `equal`, `eia426b` or a table, and the phases `iec`. The `info` output returns the tone grid, phases and crest factor.
- **Arbitrary waveform:** yes; any Octave vector can be played with `mataa_measure_signal_response`.
- **Bursts:** windowed bursts can be built with `mataa_signal_window` (generator example 3).
- **Tone locked to an FFT bin:** yes; `mataa_measure_HD_noise` "adjusts f0 to the centre of the closest FFT bin", and `sine_distortion` does the same.
- **Not offered:** modulation, dither, and the J-test.

**C5. Distortion.**
- **Harmonic levels, THD and THD+N: yes.** `mataa_measure_HD_noise(f0,T,fs,N_h,…,window,fLow,fHigh,N_avg,T_settle)` returns the harmonic amplitudes and phases, the THD and the THD+N, normalised to the fundamental. The help text follows the Analog Devices MT-003 convention and explicitly discourages the Audio Precision normalisation to the full signal.
- **SNR, SINAD, ENOB, noise level and dynamic range:** no dedicated outputs; MT-003 is cited only as a reference.
- **Intermodulation: partly.** A two-tone spectrum can be obtained with `mataa_measure_sine_distortion([f1 f2],…)`. There is no SMPTE, DIN, CCIF, DFD, MD or DIM computation.
- **Multitone TD+N: yes.** `mataa_measure_multitone` returns `D_mtn_mean` and `D_mtn_coh` (the square root of unexcited over excited power) and per-band 1/6-octave values. It also returns `rho` and `lag` (period-to-period correlation) and `leakage`.
- **Distortion against frequency: from a sweep, yes.** `mataa_measure_HD_farina` uses the Farina exponential sweep with an integer number of octaves ending at Nyquist. Each harmonic is windowed out and given as a level at the drive level. A theory page covers the method (M:docs/theory/farina.rst).
- **Stepped distortion against frequency, distortion against level, and crosstalk:** no dedicated functions (inference: they would be user loops).
- **GedLee metric:** yes (`mataa_measure_GedLee`).

**C6. Frequency and impulse response.**
- **Log-sweep impulse response: yes.** `mataa_measure_IR(test_signal,fs,N,latency,loopback,cal,unit)` works with any stimulus ("chirp, MLS, pink noise, Dirac, etc."), deconvolved in the frequency domain.
- **Transfer function against a reference channel: yes, without coherence.** This is the `loopback` mode with the REF channel.
- **Stepped sine and MLS: partly.** The `stepsweep` signal and MLS can serve as stimuli. **(Inference)** There is no Hadamard MLS engine.
- **Windows and gating: yes.** `mataa_guess_IR_start`, `mataa_signal_crop`, half windows, and `mataa_IR_remove_echo`.
- **Minimum phase: yes.** `mataa_minimum_phase` uses the cepstral method.
- **Group delay: no dedicated function.**
- **Smoothing: yes**, octave and ERB.
- **Decay views: yes.** Cumulative spectral decay (`mataa_IR_to_CSD`), energy-time curve (`mataa_IR_to_ETC`), step response (`mataa_IR_to_SR`), and tone-burst energy storage (`mataa_IR_to_TBES`).
- **Low-frequency splicing:** `mataa_IR_to_FR_LFextend`, `mataa_FR_extend_LF`, and microphone-in-box conversion (`mataa_FR_inbox_convert`).
- **Clock-drift correction: no.**
- **Loopback calibration: yes**, through the REF channel and the calibration files.

**C7. Impedance and Thiele–Small parameters.**
- **Impedance: yes, complex.** `mataa_measure_impedance(fLow,fHigh,R,fs,resolution,…)` sweeps and uses a series reference resistor between the REF and DUT channels; the help includes a circuit sketch.
- **Component values (L, C, Q, D): no dedicated function.**
- **Thiele–Small: yes.**
  - `mataa_impedance_fit_speaker_LR2` fits Rdc, f0, Qe, Qm, L1, L2 and R2.
  - `mataa_impedance_speaker_model_WRIGHT` gives the Wright model.
  - `mataa_speaker_TSP_addmass` obtains Vas, Cms and Mms by the added-mass method.

**C8. Microphone correction, SPL, room, STI, EQ and directivity.**
- **Microphone correction and SPL calibration: yes, and very complete** (M:docs/manual/calibration.rst).
  - DAC (V), SENSOR or MICROPHONE (V/Pa) and ADC (1/V) device files are linked by CHAIN files.
  - Transfer functions are given as frequency, dB and optional phase; when phase is absent it is computed as minimum phase.
  - "Autoscaling" functions read the ranges of the RTX6001 analyser over USB.
  - dB units are dB-V, dB-SPL and dB-FS (AES17 full-scale sine), with ratio units written as dB-X/Y.
  - The check procedure uses a 94 dB calibrator, which should read "1.41 Pa peak".
- **Room parameters and STI: no.**
- **Equaliser design: no.**
- **Directivity: partly.** ComXim turntable control over USB serial (`mataa_turntable_open`, `moveto`, `moveby`, `position`, `zero`, `close`; M:README.txt). The landing figure shows directivity, but no polar-plot function exists in mataa_tools.

**C9. Units, recording, files and automation.**
- **Physical units: yes**, as under C8.
- **Recording to disk:** `mataa_audio_record` captures only; `mataa_signal_save` writes MAT v6; the scripts `save('-V7', …mat)`.
- **Offline analysis: yes.** `mataa_measure_IR_external` and `mataa_measure_signal_response_external` record a stimulus WAV played on an external player; `mataa_stimulus_wav_write` and `mataa_stimulus_wav_read` prepare it.
- **Import:** AIFF, FRD, TMD, ARTA PIR and MLSSA .TIM/.FRQ.
- **Export:** FRD and TMD.
- **Automation:** all of Octave scripting.
- **Simulated input: partly.** `mataa_IR_demo` provides the FE108 and CAFMEH impulse responses, and demo TMD files are included.
- **Uncertainty: no.** Only the multitone diagnostics `rho`, `lag` and `leakage`.
- **Pulse-height spectrum: no.**

**C10. Other features.**
- **Ready-made scripts:** acoustic, electronic, harmonic-distortion and impedance measure/process scripts, `mataa_selftest` and a loudspeaker demo (M:docs/manual/working.rst "Ready-made scripts").
- **Installer:** `install.sh` with `--yes`, `--input-device` and `--output-device`.
- **Interchannel delay setting**, as under B.
- **RTX6001 USB autoscaling**, as under C8.
- **Settings file:** `~/.mataa_settings.mat`.

### D. Automation and data formats

- **Data formats:** MAT for raw data, TMD (time and value text), FRD (frequency, magnitude, phase text, `*` comments), and plain-text calibration files with keyword = value lines and a table.
- **Scripting:** Octave throughout. The function help headers are the reference, and the online manual is generated from them (M:README.txt "Contributing").

---

## Cross-program summary of Windows input paths and lost-buffer handling

| Program | Windows APIs reached | Exclusive or ASIO | Sample rate | Lost-buffer detection |
|---|---|---|---|---|
| OSM 1.5.2 | WASAPI shared, ASIO | ASIO yes; WASAPI exclusive no | device default or ASIO current rate, not user-selectable | none; WASAPI silent packets dropped without zero-fill |
| Friture 0.54 | MME, DirectSound, WDM-KS, WASAPI (PortAudio, non-ASIO DLL) (inference) | no | fixed 48 kHz | counts rtmixer input overflows and shows XRUNs, but does not invalidate data |
| HiFiScan 1.5.2 | PortAudio default device only (inference) | no | 8 kHz to 384 kHz list | none (`_status` ignored) |
| MATAA (e3450217) | whatever the user's PlayRec build includes; legacy TestTone is ASIO only | build-dependent | 8 kHz to 384 kHz tested | PlayRec skipped-sample count checked only in the spectrum analyser |

---

## Pages, documents and source files read (all on 7 December 2026)

### Open Sound Meter

**Web pages**
- https://opensoundmeter.com/
- https://opensoundmeter.com/en/download
- https://opensoundmeter.com/en/releases
- https://opensoundmeter.com/en/about
- https://opensoundmeter.com/en/eula

**GitHub API**
- https://api.github.com/repos/psmokotnin/osm, plus its /releases, /tags, /commits and /git/trees/master endpoints

**PDF**
- https://github.com/psmokotnin/osm/releases/download/v1.5/overview.pdf (all 75 slides, rendered and read)

**Source files** under https://raw.githubusercontent.com/psmokotnin/osm/v1.5.2/
- Project files: README.md, OpenSoundMeter.pro, future.tasks, docs/about.md, docs/index.md, docs/tools.md, docs/download.md, docs/support.md, docs/privacy.md
- src/audio: client.cpp, client.h, format.cpp, format.h, plugin.cpp, plugin.h, stream.cpp, plugins/wasapi.cpp, plugins/wasapi.h, plugins/asioplugin.cpp, plugins/asioplugin.h, plugins/alsa.cpp, plugins/coreaudio.cpp
- src/math: windowfunction.cpp, windowfunction.h, weighting.cpp, meter.cpp, meter.h, leq.cpp, leq.h, averaging.cpp, averaging.h, coherence.cpp, coherence.h, deconvolution.cpp, deconvolution.h, fouriertransform.cpp, fouriertransform.h, bandpass.cpp, notch.cpp, equalloudnesscontour.cpp
- src/source: measurement.cpp, measurement.h, stored.cpp, stored.h, union.cpp, union.h, equalizer.cpp, filtersource.cpp, standardline.cpp, sourcewindowing.cpp, group.cpp
- src/generator: generator.cpp, generator.h, generatorthread.cpp, sinsweep.cpp, sinnoise.cpp, sinburst.cpp, burstnoise.cpp, mlsplus.cpp, mnoise.cpp, musicnoise.cpp, wav.cpp, outputdevice.cpp, pinknoise.cpp, brownnoise.cpp, whitenoise.cpp
- src/remote: server.cpp, server.h, network.cpp, network.h, remoteclient.cpp, generatorremote.cpp, tcpreciever.cpp
- src/chart: type.h, variablechart.cpp, meterplot.cpp, crestfactorplot.cpp, levelplot.cpp, spectrogramplot.cpp, magnitudeplot.cpp, levelobject.h, levelobject.cpp, frequencybasedserieshelper.cpp, opengl/magnitudeseriesrenderer.cpp, opengl/rtaseriesrenderer.cpp
- src/meta: metameasurement.cpp, metameasurement.h, metawindowing.cpp, metafilter.cpp, metaequalizer.cpp, metastored.cpp
- Other src files: abstract/source.cpp, abstract/levelsdata.cpp, abstract/levelsdata.h, common/wavfile.cpp, sourcelist.cpp, inputdevice.cpp, main.cpp, targettrace.cpp
- qml: Calculator.qml, Generator.qml, GeneratorProperties.qml, source/MeasurementProperties.qml, source/StoredProperties.qml, source/WindowingProperties.qml, source/FilterProperties.qml, source/EqualizerProperties.qml, source/StandardLineProperties.qml, SPL/MeterProperties.qml, Plot/RTAProperties.qml, Plot/MagnitudeProperties.qml, Plot/SpectrogramProperties.qml, menu/Top.qml, menu/Side.qml

### Friture

**Web pages**
- https://friture.org/
- https://friture.org/features.html
- https://friture.org/download.html
- https://python-sounddevice.readthedocs.io/en/0.5.2/installation.html
- https://raw.githubusercontent.com/spatialaudio/portaudio-binaries/master/README.md

**APIs**
- GitHub API repo, releases, tags, commits, and the v0.54 and master trees
- https://pypi.org/pypi/friture/json

**Source files** under https://raw.githubusercontent.com/tlecomte/friture/v0.54/
- Project files: README.rst, INSTALL.md, pyproject.toml, setup.py, doc/index.rst, main.py, ui/settings.ui, friture.spec, installer/pyinstaller-hooks/hook-sounddevice.py
- friture/ core and widgets: \_\_init\_\_.py, audiobackend.py, audiobuffer.py, audioproc.py, analyzer.py, settings.py, ui_settings.py, dockmanager.py, widgetdict.py, defaults.py, iec.py, ballistic_peak.py, store.py, ringbuffer.py, exceptionhandler.py, main_toolbar_view_model.py, about.py, statisticswidget.py, histplot.py
- friture/ analysis: scope.py, scope_data.py, spectrum.py, spectrum_settings.py, spectrumPlotWidget.py, spectrogram.py, spectrogram_settings.py, octavespectrum.py, octavespectrum_settings.py, octavefilters.py, filter.py, filter_design.py, levels.py, levels_settings.py, longlevels.py, longlevels_settings.py, delay_estimator.py, pitch_tracker.py, pitch_tracker_settings.py, signal/correlation.py, plotting/frequency_scales.py
- friture/ generator and playback: generator.py, generators/sine.py, generators/sweep.py, generators/burst.py, generators/pink.py, generators/white.py, playback/player.py, playback/control.py
- friture/ QML: Scope.qml, Generator.qml, generators/SweepSettings.qml, generators/SineSettings.qml, generators/BurstSettings.qml

### HiFiScan

**Web pages**
- https://github.com/erdewit/HiFiScan (for the archive notice)

**APIs**
- GitHub API repo, releases, tags, commits and tree
- https://pypi.org/pypi/hifiscan/json

**Source files** under https://raw.githubusercontent.com/erdewit/HiFiScan/master/
- README.rst, setup.py, requirements.txt
- hifiscan/\_\_init\_\_.py, hifiscan/\_\_main\_\_.py, hifiscan/analyzer.py, hifiscan/app.py, hifiscan/audio.py, hifiscan/io_.py
- chirp.ipynb (code cells only)

### MATAA

**Web pages**
- https://mataa.readthedocs.io/en/latest/ (landing page)
- https://mbrennwa.github.io/mataa/ (status 200)
- https://sourceforge.net/projects/mataa/
- https://mbrennwa.github.io/mataa/documentation/MATAA_manual.pdf (404), with the Wayback availability and CDX queries described above
- https://github.com/mataa-project (404)

**APIs**
- GitHub API for mbrennwa/mataa: repo, commits, tags, releases and the main tree
- GitHub API for mbrennwa/playrec: repo and tree

**Source files** under https://raw.githubusercontent.com/mbrennwa/mataa/e3450217eeb6db681ff4cdaa752d791abcf40aa8/
- All 189 text files in that tree. The ones cited above are README.txt, index.html, docs/index.rst, docs/manual/installation.rst, docs/manual/setup.rst, docs/manual/working.rst, docs/manual/calibration.rst, docs/manual/primer.rst, docs/manual/testtone.rst, docs/theory/farina.rst, mataa_tools/*.m (every help header), mataa_tools/private/*.m, mataa_scripts/*.m, TestTone/source/TestTonePA19.c and the tests/*.m files.

**PlayRec**
- https://raw.githubusercontent.com/mbrennwa/playrec/master/README.md
- https://raw.githubusercontent.com/mbrennwa/playrec/master/src/pa_dll_playrec.c
