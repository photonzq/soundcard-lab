# soundcardlab

An audio-interface measurement suite for **Windows** (WASAPI and optional ASIO) and **Linux** (ALSA and PipeWire/PulseAudio) that turns a PC sound card or USB audio interface into a benchtop-style digital signal analyser: oscilloscope, spectrum and zoom-spectrum analyser, signal generator, lock-in amplifier, frequency-response analyser, automated sweeper, impedance analyser, correlation analyser, meters, real-time filters, calibration, and lossless multi-stream recorder.

Built in native C++20 (`engine`, `gateway`, `recorder`, and `soundcardlab` launcher) with a browser-based interface—no Python installation is required to build or run the program.

> **Disclaimer — AI-Assisted Development**
>
> This project (including its source code, tests, and documentation) was developed with the assistance of AI tools. While the codebase includes extensive automated numerical checks and hardware tests, AI-generated code and documentation can still contain subtle defects, edge-case errors, or inaccuracies. Always verify critical measurements, calibration factors, and safety limits independently before relying on them in laboratory, production, or safety-sensitive work.

---

## Key Features

### Oscilloscope, Spectrum & Spectrogram (`/`)
- **Oscilloscope:** Real-time triggered capture (1 ms to 1 s spans), sub-sample trigger interpolation, auto/normal/free-run/single-shot modes, edge/window/pulse-width/generator-phase triggers, waveform averaging, auto-scaling, and digital-phosphor **persistence** (heat-mapped or per-channel).
- **X–Y Display (`/xy`):** Dedicated sample-by-sample Lissajous window with equal or independent scaling, RMS/correlation readouts, and persistence.
- **Spectrum & Cross-Spectrum:** Up to 262,144-point FFT, multiple windows (Rectangular, Hann, 4-term and 7-term Blackman–Harris, 7-term Albrecht minimum-sidelobe, and SciPy / HFT90D / HFT116D / HFT144D flat-tops), configurable overlap, linear/exponential/peak-hold averaging, trigger-synced FFT frames, spectral density (`dBFS/√Hz`), octave and 1/3-octave band display, and two-channel **cross-spectrum** averaging for uncorrelated-noise rejection.
- **Spectrogram & 3D Waterfall (`/waterfall`):** Live waterfall/classic spectrogram with multiple colour maps (`viridis`, `magma`, `inferno`, `cividis`, `plasma`, `turbo`) and a dedicated oblique 3D waterfall view.
- **Live Measurements:** Per-channel DC, RMS, AC RMS, peak-to-peak, crest factor, fundamental frequency/level, THD, THD+N, SINAD, SNR, ENOB, noise floor/density, and harmonics 2–5.

### Zoom Spectrum (`/zoom`)
- Narrowband high-resolution FFT around a lock-in demodulator's centre frequency using multi-stage half-band IQ decimation (>160 dB alias rejection), with live in-progress record display, spectrogram, and 3D waterfall view.

### Signal Generator (`/generator`)
- **Multi-Slot Routing & Preview:** Up to 4 phase-continuous tone oscillators and 8 simultaneous signal sources routed through a per-channel output bus matrix, with live output-ring time/spectrum preview, configurable level limiting, and a global **Stop output** emergency mute button on every page.
- **Signal Types:** Band-limited square, pulse, triangle, and sawtooth waves; Gaussian/uniform white noise, pink noise, and band-limited/speech-shaped periodic noise; linear, exponential, and synchronized logarithmic sweeps; Schroeder/random/zero-phase multitones; MLS; DC; **arbitrary waveform tables** (WAV/RF64/CSV/TXT/pasted data, alias-free cycle or native-rate playback); and **disk streaming playback**.
- **Per-Slot Filtering & Modulation:** Independent IIR/FIR filter chains per slot (Butterworth, Bessel, parametric peaking/notch/shelves, 10-band octave / 31-band third-octave graphic EQ, linear-phase FIR from target curve, or imported coefficients), burst gating, and AM / PM / FM modulation (from an internal oscillator, another generator row, or an external input).

### Digital Lock-in Amplifier (`/lockin`)
- Up to **8 simultaneous demodulators** and **2 PLLs** taking either a single input channel or a digital two-channel difference (`A − B`, computed in software from two separate input channels rather than a true hardware differential front end), with internal oscillator / generator tone / PLL references, harmonic detection, IIR or synchronous-mean filtering, ratio mode, auto-phase, real-time statistics, strip chart & X–Y plotting, disk history logging, and low-latency fast demodulators with a **PI feedback controller** acting on generator amplitude, phase, or frequency.

### Frequency Response Analyser (`/fra`)
- **Measurement Methods:** Single-channel (generator-referenced) and two-channel (reference vs. response, $H_1$, $H_2$, coherence) via **stepped sine** or **impulse response** (synchronized log sweep, linear sweep, periodic white/pink/speech noise, MLS, and external trigger).
- **Analysis & Exports:** Time-window gating, unwrapped/wrapped phase, group delay, control-loop **gain & phase margins**, synchronized-sweep harmonic distortion (THD and 2nd–4th harmonics with noise floors), rational **pole–zero curve fitting** with **MATLAB (`.m`)** and **Python (`.py`)** script export, **ISO 3382 room acoustics** (EDT, T20, T30, curvature, C50, C80, D50, Ts, INR, Schroeder decay curves), and **IEC 60268-16 Speech Transmission Index (STI)**.

### Automated Level & Frequency Sweeps (`/sweeps`)
- 1D and 2D (grid) sweeps of level and frequency measuring coherent fundamental and harmonics 2–10, THD+N, SNR, two-tone IMD (SMPTE, DIN, AES17, CCIF), compression point, and dynamic range, with automated safety stop rules (clipping, THD+N, compression, voltage/power limits).

### Impedance & Loudspeaker Analysis (`/impedance`)
- Two-terminal impedance measurements in series or shunt reference-resistor fixtures, with **thru / open / short / load** calibration sets, live spot-frequency impedance tracking, CSV/ZMA export, and **Thiele–Small loudspeaker parameter extraction** (complex LR-2 model fit or 3-point algebraic method, with added-mass and closed-box dual-sweep support).

### Correlation Analyser (`/correlation`)
- Live autocorrelation and cross-correlation (linear or circular, with optional **PHAT** phase transform), automatic peak-lag estimation in milliseconds and frames, and interactive region peak search.

### Meters & Sample Histogram (`/meters`)
- Configurable numeric dashboard (RMS, AC RMS, DC, peak, peak-hold, crest factor, A/C/Z-weighted Fast/Slow/$L_{\mathrm{eq}}$ sound levels, coherent harmonics), multi-trace trend chart, disk logging, and live sample-distribution **histogram** with Gaussian overlay and statistical moments (mean, std, skewness, excess kurtosis).

### Real-Time Input Filters (`/filters`)
- 64-bit floating-point real-time input filtering (Butterworth, bilinear Bessel, step-invariant Bessel, Gaussian FIR, and imported custom SOS/FIR coefficients) applied ahead of the filtered ring (scope, spectrum, spectrogram, meters) while preserving the raw ring for FRA, lock-in, and recordings.

### Calibration & Phase/Gain Compensation (`/calibration`)
- Physical-unit calibration for outputs and inputs (`V`, `dBV`, `dBu`, `Pa`, `dB SPL`), REW/CSV curve import, and single- or two-channel FRA loopback import.
- Real-time 64-bit **IIR response equalisation** combining minimum-phase magnitude sections (shelves/peaking) with optional causal **all-pass phase compensation** (`Gain only`, `Gain and phase`, `Phase only`) supporting `Linear phase`, `Match channels`, and `Match + linear phase` targets.

### Lossless Recording, Files & Remote Control (`/files`)
- Independent **recorder** process capturing raw 32-bit float streams with pre-trigger ring buffering, triggered event capture, and export to **WAV / RF64**, **ZIP64**, and optional **HDF5**.
- One-click **Snapshots** (CSV + `settings.json` + HDF5), per-plot CSV export, instrument **presets**, **HTTP/REST API** (with Python examples in `frontend/examples/`), LAN access (IPv4/IPv6), **mDNS** network discovery, and multi-instance support.

---

## Architecture & Supported Platforms

- **Engine (`engine/`):** Real-time audio I/O and DSP worker writing timestamped, sample-indexed ring buffers into shared memory.
  - **Windows (10/11, 64-bit):** **WASAPI** (shared, shared-raw, and exclusive modes) plus optional **ASIO** support (`ENGINE_WITH_ASIO=ON`).
  - **Linux (64-bit):** **ALSA** (`hw:` exclusive mode) and **PipeWire / PulseAudio** (shared mode via ALSA's `default` PCM) with real-time `SCHED_FIFO` thread priority.
- **Gateway & Recorder (`gateway/`):** Compiled C++ HTTP/WebSocket server (`CivetWeb` + `yyjson`) bridging the engine's shared memory to the web UI, running measurement sweeps/fits/exports, and spawning the standalone `recorder` process.
- **Web Interface (`frontend/web/`):** Static HTML/CSS/JS pages served directly by the gateway and usable from any modern browser locally or across the LAN.
- **Launcher (`launcher/`):** `soundcardlab` executable used in standalone packages to start/stop the engine and gateway together (and precompute FFTW wisdom on first launch when built with FFTW).

---

## Quick Start

Detailed platform prerequisites, optional dependencies (HDF5, FFTW, oneMKL, zlib-ng, ASIO), Linux real-time audio setup, and test suites are documented in [`BUILDING.md`](BUILDING.md).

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

# Build and start in shared mode
./build.sh
./start.sh --shared
```

### Redistributable Packages
`packaging/` builds self-contained archives (`soundcardlab-<version>-<platform>.zip` / `.tar.gz`) that run without installing external runtimes:
- **Windows:** `packaging\build_deps_windows.cmd` followed by `packaging\build_package_windows.cmd`
- **Linux:** `packaging/build_deps_linux.sh` followed by `packaging/build_package_linux.sh`

---

## Repository Layout

| Path | Description |
|---|---|
| `engine/` | Native C++20 audio engine, DSP core, shared-memory layout, and diagnostics ([`engine/README.md`](engine/README.md)) |
| `gateway/` | Compiled C++ HTTP/WebSocket gateway, measurement services, REST API, and standalone recorder ([`gateway/README.md`](gateway/README.md)) |
| `frontend/` | Web pages (`web/`), Python REST/FRA script examples (`examples/`), tools, and check suites ([`frontend/README.md`](frontend/README.md)) |
| `launcher/` | Standalone `soundcardlab` launcher for packaged builds |
| `packaging/` | Dependency build scripts, package build scripts, and archive verification checks |
| `licenses/` | License notices and full texts for the project and bundled third-party components |
| `notes/` | Architecture plan (`notes/framework/framework_plan.md`), interface specification (`notes/framework/interfaces.md`), calibration format spec, and archived verification scripts |
| `BUILDING.md` | Complete build, setup, and offline/live test instructions for Windows and Linux |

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
