# soundcardlab

**A software-defined measurement instrument for PC sound cards and USB audio interfaces.**

soundcardlab combines real-time signal generation, acquisition, spectral analysis, phase-sensitive detection, and automated measurements in a single application. On **Windows**, it supports WASAPI and optional ASIO. On **Linux**, it supports direct ALSA access and shared audio through PipeWire or PulseAudio. On **Android**, an app runs the same engine and gateway on the phone through AAudio, and its pages open in a browser on the phone or on any device of the network.

Use an audio interface to characterise amplifiers and filters, measure noise and distortion, recover weak signals with a digital lock-in amplifier, analyse feedback loops, measure complex impedance, or perform acoustic measurements.

The measurement instruments share a common acquisition engine and signal generator. Multiple instrument pages can operate concurrently, allowing signals to be observed in the time and frequency domains while measurements and recordings are in progress.

The audio engine, measurement gateway, recorder, and launcher are written in C++20. The graphical interface runs in a web browser, locally or over a network. No Python installation is required to build or run the application.

soundcardlab is meant to be not only feature-rich but also efficient: its engine, gateway and pages are optimised to stay useful on old, low-powered computers and on embedded boards with limited processing power, memory and storage.

> **Disclaimer — AI-Assisted Development**
>
> This project (including its source code, tests, and documentation) was developed with the assistance of AI tools. While the codebase includes extensive automated numerical checks and hardware tests, AI-generated code and documentation can still contain subtle defects, edge-case errors, or inaccuracies. Always verify critical measurements, calibration factors, and safety limits independently before relying on them in laboratory, production, or safety-sensitive work.

---

## Key Features

### Oscilloscope, Spectrum & Spectrogram (`/`)
- **Oscilloscope** supports 1 ms to 10 s spans, sub-sample trigger timing, auto, normal, free-run and single-shot capture, and edge, window, pulse-width and generator-phase triggers. Display options include band-limited waveform reconstruction, sample markers, averaging, auto-scaling and digital-phosphor persistence.
- **X–Y display** opens from the scope’s **X–Y** button. The Lissajous window offers equal or independent axis scales, RMS and correlation readouts, and persistence.
- **Spectrum and cross-spectrum** support FFTs up to 524,288 points, configurable overlap, trigger-synchronised frames, linear and exponential averaging, and peak hold. Windows include rectangular, Hann, 4-term and 7-term Blackman–Harris, 7-term Albrecht minimum-sidelobe, and SciPy, HFT90D, HFT116D and HFT144D flat-tops. The FFT selector shows bin spacing, equivalent noise bandwidth and record duration.
- **Spectrum displays** include spectral density (`dBFS/√Hz`), octave and third-octave bands, and two-channel cross-spectrum averaging for uncorrelated-noise rejection.
- **Background subtraction** (**Bkg** in the spectrum’s and the spectrogram’s headings, set with the gear beside it) measures the background over a chosen time, by its mean or its noise-corrected median, and subtracts it from the spectrum and the spectrogram as drawn, including their cursors, octave bands, band power and pictures. Save CSV, the Measurements panel and the 3D and zoom windows keep the raw levels.
- **Spectrogram and waterfall** show frequency against time in either orientation, with FFT lengths from 16 to 1,048,576 points and six colour maps (viridis, magma, inferno, cividis, plasma and turbo). Choose a limit of 5 to 100 rows per second and combine FFTs within each row by power averaging or peak hold. The spectrogram uses WebGL2 or Canvas 2D. Its **3D** button opens a separate waterfall window supporting WebGL2 perspective rendering (as well as oblique 2D) with adjustable viewing angle, slice spacing and level range.
- **Live measurements** include per-channel DC, RMS, AC RMS, peak-to-peak, crest factor, fundamental frequency and level, THD, THD+N, SINAD, SNR, ENOB, noise floor and density, and a configurable number of harmonics (2nd–10th by default, where in band). Crosstalk and 16-bit or 24-bit J-test analysis are also available.

### Zoom Spectrum (`/zoom`)
- Narrowband high-resolution FFT around a lock-in demodulator's centre frequency using multi-stage half-band IQ decimation (>160 dB alias rejection), with live in-progress record display, spectrogram, and 3D waterfall view.

### Signal Generator (`/generator`)
- **Routing and pass-through** use a per-channel output matrix with four tone slots and eight source slots. Two source slots are reserved for routing inputs 1 and 2 to the outputs, with a choice of raw or filtered input and adjustable gain and latency. Frequency knob adjustments preserve the running tone phase.
- **Output preview** shows the waveform and spectrum from the output ring after mixing and level limiting. **Stop output** is available on every instrument page.
- **Signal types** include band-limited square, pulse, triangle, and sawtooth waves; Gaussian/uniform white noise, pink noise, and band-limited/speech-shaped periodic noise; linear, exponential, and synchronised logarithmic sweeps; Schroeder/random/zero-phase multitones; MLS; DC; **arbitrary waveform tables** (WAV/RF64/CSV/TXT/pasted data, alias-free cycle or native-rate playback); and **disk streaming playback**.
- **Per-slot filtering and modulation** provide independent IIR/FIR filter chains per slot (Butterworth, Bessel, parametric peaking/notch/shelves, 10-band octave / 31-band third-octave graphic EQ, linear-phase FIR from target curve, or imported coefficients), burst gating, and AM / PM / FM modulation (from an internal oscillator, another generator row, or an external input).

### Digital Lock-in Amplifier (`/lockin`)
- Up to **8 simultaneous demodulators** and **2 PLLs** taking either a single input channel or a digital two-channel difference (`A − B`, computed in software from two separate input channels rather than a true hardware differential front end), with internal oscillator / generator tone / PLL references, harmonic detection, IIR or synchronous-mean filtering, ratio mode, auto-phase, real-time statistics, strip chart & X–Y plotting, disk history logging, and low-latency fast demodulators with a **PI feedback controller** acting on generator amplitude, phase, or frequency.
- How well it works on a real interface, measured on a Topping E2x2: its dynamic range and reserve, and the stability of the level and the phase it reads, in [`notes/lockin_performance.md`](notes/lockin_performance.md).

### Frequency Response Analyser (`/fra`)
- **Measurement modes** include single-channel measurements referenced to the generator and two-channel measurements of the response relative to a reference input (H<sub>1</sub>, H<sub>2</sub> and coherence). Both support raw or filtered input, with correction for the input filter’s response.
- **Stepped sine** supports automatic frequency-grid refinement and excitation-level adjustment. By default, single-channel measurements normalise gain to 0 dB at 1 kHz and retain the measured phase.
- **Impulse response** supports synchronised logarithmic sweeps, linear sweeps, periodic white, pink or speech-shaped noise, MLS and external triggering. Adjust the time gate to recalculate magnitude and phase. A synchronised logarithmic sweep also yields THD and individual harmonics up to the 5th, with noise-floor estimates where each harmonic is in band.
- **Response and loop analysis** includes measurement history and overlays, wrapped or unwrapped phase, minimum phase and excess phase (Bode log-frequency Hilbert integral), measured/minimum/excess group delay, Nyquist and Nichols plots, and gain and phase margins.
- **Time response** derives step and impulse responses on a scrollable panel with history and curve-fit overlays: direct inverse FFT for stepped-sine measurements (with selectable DC hold or AC taper), direct integration for measured impulses, and exact continuous-time analytical responses for pole–zero fits, with rise-time/overshoot readouts, hover marker readouts, and CSV export.
- **Curve fitting and export** let you compare a rational pole–zero model with the measured response, save frequency points as CSV, export the impulse as WAV, and save the measurement and fitted model as MATLAB (`.m`) or Python (`.py`) scripts.
- **Import…** reads FRD files, the FRA page’s own CSV files and generic text files of frequency, gain in dB and an optional phase into the measurement history. A file without phase receives the minimum phase of its gain, and an imported response offers the same overlays, time response and curve fitting as a measured one.
- **Room acoustics and speech intelligibility** include ISO 3382 parameters (EDT, T20, T30, curvature, C50, C80, D50, Ts and INR), Schroeder decay curves, decay views (windowed, cumulative spectral decay and burst decay), and the IEC 60268-16 Speech Transmission Index (STI).

### Automated Level & Frequency Sweeps (`/sweeps`)
- 1D and 2D (grid) sweeps of level and frequency measuring coherent fundamental and harmonics 2–10, THD+N, SNR, two-tone IMD (SMPTE, DIN, AES17, CCIF), compression point, and dynamic range, with automated safety stop rules (clipping, THD+N, compression, voltage/power limits).

### Impedance & Loudspeaker Analysis (`/impedance`)
- Two-terminal impedance measurements in series or shunt reference-resistor fixtures, with **thru / open / short / load** calibration sets, live spot-frequency impedance tracking, CSV/ZMA export, ZMA import (**Import ZMA…**: the file stands in for the device sweep, Thiele–Small extraction included, until the next sweep or Clear), and **Thiele–Small loudspeaker parameter extraction** (complex LR-2 model fit or 3-point algebraic method, with added-mass and closed-box dual-sweep support).

### Correlation Analyser (`/correlation`)
- Live autocorrelation and cross-correlation (linear or circular, with optional **PHAT** phase transform and optional per-record mean removal, off by default), automatic peak-lag estimation in milliseconds and frames, and interactive region peak search.

### Meters & Sample Histogram (`/meters`)
- Configurable numeric dashboard (RMS, AC RMS, DC, peak, peak-hold, crest factor, A/C/Z-weighted Fast/Slow/L<sub>eq</sub> sound levels, coherent harmonics), multi-trace trend chart, disk logging, and live sample-distribution **histogram** with Gaussian overlay and statistical moments (mean, std, skewness, excess kurtosis).
- Peak readings can use the original samples, parabolic interpolation, or 4× oversampling with parabolic refinement (default). The Peak panel shows `OVER` when the estimated true peak exceeds full scale while all samples remain below it.

### Real-Time Input Filters (`/filters`)
- 64-bit floating-point real-time input filtering (Butterworth, bilinear Bessel, step-invariant Bessel, Gaussian FIR, and imported custom SOS/FIR coefficients) applied ahead of the filtered ring (scope, spectrum, spectrogram, meters) while preserving the raw ring for FRA, lock-in, and recordings.

### Calibration & Phase/Gain Compensation (`/calibration`)
- Physical-unit calibration for outputs and inputs (`V`, `dBV`, `dBu`, `Pa`, `dB SPL`), REW/CSV curve import, and single- or two-channel FRA loopback import.
- Real-time 64-bit **IIR response equalisation** combining minimum-phase magnitude sections (shelves/peaking) with optional causal **all-pass phase compensation** (`Gain only`, `Gain and phase`, `Phase only`) supporting `Linear phase`, `Match channels`, and `Match + linear phase` targets.

### Lossless Recording, Files & Remote Control (`/files`)
- Independent **recorder** process capturing raw input, filtered input or output streams as 32-bit floats with pre-trigger ring buffering, triggered event capture, and export to **WAV / RF64**, **ZIP64**, and optional **HDF5**, plus a one-click **normalized WAV** copy for listening (**Normalize** on the Files page: 24-bit, peak at −1 dBFS, kept with its recording).
- One-click **Snapshots** (CSV + `settings.json` + optional HDF5), per-plot CSV export, **plot pictures** (right-click any plot for a PNG with a bar showing the page, time, settings and cursor readout: **Save picture**, **Save to the data folder**, or **Copy picture** where the browser allows; saved files also carry these details as PNG text), instrument **presets**, **HTTP/REST API** (with Python examples in `frontend/examples/`), LAN access (IPv4/IPv6), **mDNS** network discovery, and multi-instance support.

---

## Architecture & Supported Platforms

- **Engine (`engine/`)** handles real-time audio I/O and DSP. Separate timestamped, sample-indexed ring buffers in shared memory hold the raw input, filtered input and output. The output ring contains the samples sent to the audio device. The analyser and recorder can read the streams concurrently.
  - **Windows (10/11, 64-bit):** **WASAPI** (shared, shared-raw, and exclusive modes) plus optional **ASIO** support (`ENGINE_WITH_ASIO=ON`).
  - **Linux (64-bit):** **ALSA** (`hw:` exclusive mode) and **PipeWire / PulseAudio** (shared mode via ALSA's `default` PCM) with real-time `SCHED_FIFO` thread priority.
  - **Android (9 or newer, 64-bit ARM):** **AAudio** (shared mode, with Android's processing or without it, and exclusive mode where the device grants it), run by the app in `android/`, which starts the engine and the gateway and shows the pages' address.
- **Gateway and recorder (`gateway/`)** provide the compiled C++ HTTP/WebSocket server (`CivetWeb` + `yyjson`) bridging the engine's shared memory to the web UI, running measurement sweeps/fits/exports, and spawning the standalone `recorder` process.
- **Web interface (`frontend/web/`)** consists of static HTML/CSS/JS pages served directly by the gateway and usable from any modern browser locally or across the LAN.
- **Launcher (`launcher/`)** provides the `soundcardlab` executable used in standalone packages to start and stop the engine and gateway together (and precompute FFTW wisdom on first launch when built with FFTW).

---

## Quick Start

Detailed platform prerequisites, optional dependencies (HDF5, FFTW, oneMKL, zlib-ng, ASIO), Linux real-time audio setup, and test suites are documented in [`BUILDING.md`](BUILDING.md).

**Network access is enabled by default.** The gateway listens on all IPv4 interfaces (`0.0.0.0`) and asks for no password. Any device that can reach the gateway can control the instrument, including its signal outputs. Open `http://127.0.0.1:8765/` locally or use the network addresses printed at startup.

To add IPv6, use `-IPv6` with `start.ps1` or `--ipv6` with `start.sh` or the packaged launcher. To restrict access to this computer, use `-LocalOnly` or `--local-only`, respectively.

### Windows (PowerShell)
```powershell
# Build engine, gateway, and recorder (requires Visual Studio 2022+ C++ workload)
.\build.ps1

# Launch in shared audio mode and open http://127.0.0.1:8765/
.\start.ps1 -Shared
```

### Linux
```bash
# Install core build dependencies (Ubuntu/Debian example; see engine/README.md for Fedora/Arch/openSUSE)
sudo apt update
sudo apt install -y build-essential cmake ninja-build git pkg-config libasound2-dev libhdf5-dev

# Build (GCC default; pass --compiler clang for LLVM/Clang) and start in shared mode
./build.sh
./start.sh --shared
```

Omit `-Shared` / `--shared` to open the audio interface in exclusive mode instead of sharing it with other applications.

### Android
The APK is built on a Linux x86-64 computer with the Android SDK and NDK; [`BUILDING.md`](BUILDING.md) ("A build for Android phones") sets them up once.
```bash
# HDF5 for the phone, once
packaging/build_deps_android.sh

# The programs and the APK: --release for others, --debuggable for trials
sh android/build_apk.sh --build --release
adb install -r ~/soundcard-app-build/soundcardlab.apk
```
Start the app on the phone and open the address it shows.

### Redistributable Packages
`packaging/` builds self-contained archives (`soundcardlab-<version>-<platform>.zip` / `.tar.gz`) that run without installing external runtimes:
- **Windows:** `packaging\build_deps_windows.cmd` followed by `packaging\build_package_windows.cmd`
- **Linux:** `packaging/build_deps_linux.sh` followed by `packaging/build_package_linux.sh` (or `packaging/build_llvm_linux.sh` for an end-to-end LLVM/Clang build; see [`BUILDING.md`](BUILDING.md))

---

## Repository Layout

| Path | Description |
|---|---|
| `engine/` | Native C++20 audio engine, DSP core, shared-memory layout, and diagnostics ([`engine/README.md`](engine/README.md)) |
| `gateway/` | Compiled C++ HTTP/WebSocket gateway, measurement services, REST API, and standalone recorder ([`gateway/README.md`](gateway/README.md)) |
| `frontend/` | Web pages (`web/`), Python REST/FRA script examples (`examples/`), tools, and check suites ([`frontend/README.md`](frontend/README.md)) |
| `launcher/` | Standalone `soundcardlab` launcher for packaged builds |
| `android/` | The Android app (Java, the JNI bridge and the manifest) and `build_apk.sh`, which builds its APK without Gradle |
| `packaging/` | Dependency build scripts, package build scripts, and archive verification checks |
| `licenses/` | License notices and full texts for the project and bundled third-party components |
| `notes/` | Architecture plan (`notes/framework/framework_plan.md`), interface specification (`notes/framework/interfaces.md`), calibration format spec, and archived verification scripts |
| `BUILDING.md` | Complete build, setup, and offline/live test instructions for Windows, Linux and Android |

---

## License

### Project Code — MIT License
The original source code of **soundcardlab** (the engine, gateway, recorder, launcher, web pages, scripts, and documentation authored for this project) is licensed under the **MIT License**. See [`LICENSE`](LICENSE) for the full text.

### Third-Party GPL Portions & Distribution Terms
Certain optional third-party components—included in standard binary packages and optional feature builds—are licensed under the **GNU General Public License (GPL)**:

| Component | License | Role & Build Option |
|---|---|---|
| **FFTW 3.3.10** | **GPL-2.0-or-later** | Optional double-precision FFT backend (`ENGINE_FFTW` / `GATEWAY_FFTW`, enabled in release packages). When disabled, the build falls back to **pocketfft** (3-clause BSD). |
| **Steinberg ASIO SDK 2.3.5** | **GPL-3.0** (GPLv3 option) | Optional Windows-only ASIO host files in `engine/third_party/asiosdk/` (`ENGINE_WITH_ASIO`, enabled in Windows release packages). *ASIO is a registered trademark of Steinberg Media Technologies GmbH.* |

**Effect on combined builds and redistribution:**
- **Source-only / permissive builds** (built without `ENGINE_FFTW`, `GATEWAY_FFTW`, and `ENGINE_WITH_ASIO`) link only permissively licensed components alongside the MIT-licensed project code.
- **Builds or packages linked with FFTW** must be distributed as a whole under the **GPL-2.0-or-later** (see `licenses/FFTW-COPYING.txt`).
- **Windows builds or packages linked with both FFTW and the Steinberg ASIO SDK** (under its GPLv3 option) must be distributed as a whole under the **GPL-3.0** (see `licenses/GPL-3.0.txt`), which FFTW's "version 2 or later" clause permits.

### Other Third-Party Components
The project also incorporates or adapts permissively licensed third-party libraries and assets, including **CivetWeb** (MIT), **yyjson** (MIT), **pocketfft** (3-clause BSD), numerical routines ported from **SciPy** and **NumPy** (3-clause BSD), **HDF5** (BSD-style, optional), **zlib** / **zlib-ng** (zlib license, optional), the **Selawik** font (SIL OFL 1.1), UI icon font assets (MIT), and scientific colour maps (`turbo` under Apache-2.0; `viridis`/`magma`/`inferno`/`plasma`/`cividis` under CC0).

See [`licenses/README.txt`](licenses/README.txt) and the files in [`licenses/`](licenses/) for the complete list of notices and license texts.
