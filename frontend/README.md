# The pages and the checks: scope, spectrum, spectrogram, measurements and signal generator

A web page that shows the engine's input as a triggered scope, an averaged spectrum and a spectrogram with basic
measurements of both, and sets a tone and the generator's other signals on the output, served by the gateway
(`gateway/`, a compiled program; `gateway/README.md`). The
engine computes the scope and the spectrum itself and publishes them in shared memory; the gateway sets them with
commands, forwards them, and computes the spectrogram and the measurements. A second page, the generator page, shows
the generator as a block diagram, with the routing of the tone and the sources to the outputs, beside a preview of
what the engine gives the output device in time and in frequency. The interfaces between the engine, the gateway and
the pages are specified in `notes/framework/interfaces.md`; the design is in `notes/framework/framework_plan.md`
(Sections 7, 10 and 14).

## Browsers

The pages need Chrome or Edge 114 or later, Firefox 125 or later (127 for Copy picture), or Safari 17 or later,
which every Mac on macOS 12 Monterey or newer can install (`notes/framework/framework_plan.md`, Section 171). The
checks run Microsoft Edge on Windows and Google Chrome or Chromium on Linux; Firefox and Safari are not checked.

## Display settings

The gear beside the output indicator opens **Settings**, whose **Display** section holds these. (Its **Audio
interface** section chooses the input's and the output's device, mode and rate and opens them again after a device was
unplugged, and its **Engine** section has Shut down; `notes/framework/interfaces.md`, Section 9.7.) For a slower
computer, try **15 frames/s** under **Plot redraws**. On a high-density screen, **Low-power drawing** also reduces
the number of pixels the browser paints. Plot text and lines may look coarser. Choose **Automatic** and turn low-power drawing off
to restore the defaults.

The settings apply to all open tabs at the same gateway address and persist in this browser. They change
how often the plots are drawn and the resolution of the canvases. Sampling, FFT length, lock-in output rate,
readings and recorded data keep their own settings.

## Pictures of the plots

A right-click on a plot takes its picture and opens a small menu: **Save picture** downloads it as a PNG, **Copy
picture** puts it on the clipboard (when the page is opened on the gateway's own computer, as `localhost` or
`127.0.0.1`), and **Save to the data folder** keeps it in the data folder's `pictures` folder, which the Files page
lists. The picture is the plot as shown, at the screen's resolution and in its theme, under a bar with the page's name,
the panel's title, the date and time, the heading's values and, after a right-click in the plot area, the cursor's
readout; a right-click in a margin gives a picture without the cursor. On the main page the bar also gives each plot's
settings (the FFT's points, window and ENBW, the averaging, the trigger) and what it shows (the channels, the
cross-spectrum, the scope's average and persistence). Shift with the right-click opens the browser's own menu
(`notes/framework/interfaces.md`, Section 9.15).

**Background subtraction.** **Bkg** in the heading of the spectrum and of the spectrogram subtracts a background from
the plot, bin by bin in power; the gear beside it opens **Background**, which sets the average (mean or median) and its
length (1 s by default) and has **Measure** and **Clear**. Turning Bkg on measures a background first when none
matches the plot's FFT length, window and channel. While it is on, Bottom moves to the background's own floor (the
level below which 5 % of its bins lie). It removes steady lines such as hum and the mean noise floor, not the noise's
scatter: average the spectrum to see below the background. Save CSV, Measurements and the 3D and zoom windows keep
the raw levels; a picture of the plot says that the background was subtracted (`notes/framework/interfaces.md`,
Section 9.16).

## What runs where

| Part | File | Role |
|---|---|---|
| Engine | `engine/apps/engine_main.cpp`, built as `engine.exe` | Opens one input and one output stream, writes the input into its stream mapping, runs the live oscilloscope and spectrum and publishes them in the results mapping, plays the generator's tones and sources, and takes commands from the command ring in shared memory |
| Helper library | `engine/src/shm_access.cpp`, built as `shm_access.dll` with the engine's check programs (the target `diagnostics`) or by its name | Atomic loads, stores, fetch-and-add and compare-and-swap for the counters in shared memory; whether a client could do without it is examined in `notes/framework/interfaces.md`, Section 7.1 |
| Check library | `frontend/scm_client/` | The Python code the checks use: `layout` (the shared structures as NumPy types), `atomics`, `shm`, `engine` (finding the engine, state, events, client registration, commands), `reader` (the stream mapping's reader, Eq. 7 of the plan), `results` (the results mapping's reader), and the reference computations the checks judge results by: `processing` (scope, spectrum and spectrogram rows), `measure` (the measurements), `monitor` (the output preview), `input_filter` and `genfilter` (the filters' designs with SciPy), `calibration` (conversions and the equaliser), `delta`, `meters`, `fra`, `impedance` and `accent` |
| Gateway | `gateway/`, built as `gateway.exe` and `recorder.exe` | Serves the pages, sets the engine's processing with commands and sends the pages their results over a WebSocket, computes the spectrogram rows and the measurements, runs the measurements of every page, and starts the recorder; `gateway/README.md` describes its parts and its checks |
| Pages | `frontend/web/` | `index.html`, `style.css` (every colour with its source, and the rules several pages share), each page's own stylesheet for the rules that page alone uses (`index.css`, `generator.css`, `lockin.css`, `fra.css`, `files.css`, `impedance.css`; the Calibration, Filters, Meters and Sweeps pages keep theirs in a `<style>` block), `colormaps.js` (the spectrogram's colour maps), `app.js` (drawing and controls), `plot.js` (the plot area and axes both pages use), the generator page `generator.html` with `generator.js`, the Meters page `meters.html` with `meters.js` and `histogram.js` (its histogram panel), the Sweeps page `sweeps.html` with `sweeps.js` (interfaces.md, Section 26.4), the Filters page `filters.html` with `filters.js` (the input filter, `notes/framework/interfaces.md`, Section 20), `genfilter.js` (the filter editor of a generator slot, shared by the generator page and the FRA page, Section 25), the Calibration page `calibration.html` with `calibration.js`, `units.js` (every page's choice of units, Section 22.6), and `fonts/` (Selawik's WOFF2 files and `scm-icons.woff2`, the fonts for systems without the Windows fonts, each with its licence; interfaces.md, Section 9) |
| Tools | `frontend/tools/` | `make_colormaps.py`, which writes `colormaps.js` from matplotlib's colour-map tables; `make_impedance_equations.js`, which writes `impedance_equations.js`, the impedance page's equations as MathML, with KaTeX (`node frontend\tools\make_impedance_equations.js <path to katex.min.js>`); `perf_profile.py` and `perf_sampler.py`, the profiler of the pages, the gateway and the engine, `perf_matrix.py`, which runs it over pass rates and picture rates, and `persist_measure.py`, the scope's persistence measured end to end (below, Profiling); `make_icon_font.py`, which writes `web/fonts/scm-icons.woff2`, the icon font for systems without the Segoe icon fonts, and its licence, from twelve SVGs of Fluent UI System Icons (`python frontend\tools\make_icon_font.py <folder with the SVGs and LICENSE> --commit <commit> [--fit]`) |
| Checks | `frontend/checks/` | The checks of the pages (`*.js`, in Node with stand-ins), the reference checks of the check library, and the live checks that start the engine and the gateway (below); the gateway's own check programs are in `gateway/checks` |

## Building and starting

`.\build.ps1` at the repository's root builds both in one command, from any PowerShell (BUILDING.md, "A development
build"). By hand, the engine and the gateway are built with their presets, from a "Developer PowerShell for VS" window
(the engine's targets `engine` and `shm_access`, `engine/README.md`; the gateway's `gateway` and `recorder`,
`gateway/README.md`):

```powershell
Push-Location engine
cmake --preset msvc-release
cmake --build --preset msvc-release --target engine shm_access
Pop-Location
Push-Location gateway
cmake --preset msvc-release
cmake --build --preset msvc-release
Pop-Location
```

They build into `%LOCALAPPDATA%\soundcard-engine-build\msvc-release` and `%LOCALAPPDATA%\soundcard-gateway-build\msvc-release`.
Then, from the repository folder,

```powershell
.\start.ps1 -Shared
```

starts the engine and the gateway in that window and opens `http://127.0.0.1:8765/` once the gateway answers; Ctrl+C
or closing the window stops both. `-Shared` shares the input and the output with other programs; without it the engine
opens both exclusively, timer-driven, its default. `-EngineArgs` passes further engine options (`engine.exe --help`
lists them: devices, buffer, level limit, ramp time), `-Port` the gateway's port, `-LocalOnly` keeps the page to this
computer (the gateway otherwise listens on every network interface and prints the page's addresses), `-IPv6` adds IPv6
to IPv4, and `-NoBrowser` leaves the browser alone. An engine already running is used as it is.

The two programs can also be started by hand, each in its own window: the engine first, then the gateway, which finds
the engine by itself and keeps looking if the engine starts later or restarts.

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-release\engine.exe" --capture-shared --render-shared
```

```powershell
& "$env:LOCALAPPDATA\soundcard-gateway-build\msvc-release\gateway.exe"
```

The gateway listens on every network interface by default, with no password, and prints the page's addresses at start
(`notes/framework/interfaces.md`, Section 8.9); `--local-only` keeps it to this computer, `--host` sets one address,
`--ipv6` adds IPv6 to IPv4, `--port` sets the port and `--web` the folder of the pages (by default this folder's
`web`). `recorder.exe`
must stay beside `gateway.exe`. The checks find both programs in the same build folders, or in the folders the
environment variables `SCM_ENGINE_BIN` (the engine's) and `SCM_GATEWAY_BIN` (the gateway's program or folder) name
(`scm_client/programs.py`). Every gateway a check starts gets a temporary data folder of its own with `--data-dir`
(`checks/gateway_cmd.py`, one folder for each check's process, removed at its end), and the package checks give the
launcher a home folder of their own, so that no check reads or overwrites the user's data folder, with the interface
picked last, the active channels, the calibration in force, the presets and the logs
(`notes/framework/framework_plan.md`, Section 185.18). A gateway built before the option refuses it.

On Linux the programs are `engine`, `gateway` and `recorder`, built with the presets `linux-release` and
`linux-debug` into `~/soundcard-engine-build` and `~/soundcard-gateway-build`, and the render checks use a headless
Google Chrome or Chromium; `engine/README.md` ("Setting up a Linux machine" and "Building and checking on Linux")
has the commands.

## Frequency response

**Arbitrary waveforms (short table)** are available on the [Generator](http://127.0.0.1:8765/generator) page by setting a source row's **Kind** to **Arbitrary waveform**. Tables up to 262 144 samples (~5.5 s at 48 kHz) can be loaded by uploading a `.wav`/`.rf64`/`.csv`/`.txt` file, choosing an existing WAV, CSV or recorded stream from the data folder, picking a built-in preset, or pasting numeric samples, with selectable channel / mono mix, peak normalisation, and rate-mismatch handling (**Resample**, **Play natively**, or **Refuse**). Playback supports **Cycle (alias-free harmonic)** (up to 4096 samples at any frequency, with phase trigger), **Native rate (loop)**, and **Native rate (once)**.

**Loudspeaker Thiele–Small parameters** are available in the collapsible **Loudspeaker Thiele–Small** panel on the [Impedance](http://127.0.0.1:8765/impedance) page. Capture a calibrated free-air sweep for $R_e$, $f_s$, $Z_\mathrm{max}$, $Q_{ms}$, $Q_{es}$, $Q_{ts}$, $L_e$ and EBP using either the **Complex model fit** (LR-2 voice-coil impedance model) or the classic **3-point algebraic** method, optionally add a second **Added mass** or **Closed box** sweep plus cone diameter $D_d$ (or area $S_d$) for $M_{ms}$, $C_{ms}$, $R_{ms}$, $V_{as}$, $Bl$, $\eta_0$ and sensitivity (1 W / 2.83 V at 1 m), overlay the fitted curve on $|Z|$ and Phase, and save `/impedance/ts.csv`.

**Stop output** is available from every page. It acts independently of the ordinary command queue, immediately
silences all generator tones and sources on the next render buffer, and cancels any active FRA run while leaving live
scope, spectrum and lock-in running. Audio already buffered by Windows or the device can finish playing. No resume step
is required before starting a new tone, source or measurement.

Open [FRA](http://127.0.0.1:8765/fra) from the scope, generator or lock-in page. Configure the audio devices from
Scope and spectrum, stop any playing generator sources, choose the stimulus output and response input, and press
**Run**. The scope, generator preview and lock-in can stay open during the measurement.

- **Single channel** measures against the generator. It sets the measured 1 kHz point to 0 dB and 0° by default.
  Uncheck normalization to view gain relative to the stimulus and phase referenced to the alignment burst.
- **Two channels** measures the response input against the reference input. Route the stimulus to the reference
  input and the DUT output to the response input. This mode shows H1, H2 and coherence.

The magnitude plot's range follows the curve, down to a span of ±0.1 dB, so that the ripple of a flat interface shows;
a curve flatter than that sits in the middle of ±0.1 dB.

Choose **Impulse response** to select a synchronized logarithmic sweep, linear sweep, periodic white, pink or
speech-shaped noise, MLS, or an external trigger. The periodic signals play the selected number of periods before
the decay tail. External excitation records the triggered pulse response on one input, or deconvolves the recorded
reference and response on two inputs. A positive trigger level selects a rising crossing and a negative level
selects a falling crossing. The speech-shaped option uses a generic spectral envelope.

Set the time gate on the saved impulse. **Apply gate** updates magnitude and phase. The phase can be
referenced to the measured peak or to the timing of the reference. With a single input that timing comes from the
stream timestamps, so the impulse includes the interface latency and its estimate. With two inputs the reference
and response share the input's sample clock and the impulse shows their relative timing. **Export WAV** saves the
full retained impulse with a cue at the reference origin. The Phase plot unwraps by default and can be switched
to ±180°. Gated phase is unwrapped on the full FFT grid before display sampling. Stepped phase uses the nearest
turn between measured points and requires less than 180° of true phase change between steps. **Export CSV** saves
the measured frequency points with wrapped phase.
**Loop margins** in the Phase plot's head reads the gain and phase margins off a measured open-loop response: choose
Unstable at −180° for a loop gain measured with the loop opened, or Unstable at 0° for the ratio across an injection
point in a closed loop (the reference input on the side that goes into the loop, the response input on the side that
comes back). **Group delay** adds a plot of the phase's slope. Sweeps of level, and distortion and THD+N against
frequency, are on the Sweeps page (below). The excitation's filter is set from its row's filter box on the generator page; the stepped sine and the
impulse method's excitation play through it, and the result contains it. It cannot change while a run is in progress.

With the synchronized logarithmic sweep, the **Distortion** plot shows the THD and the 2nd to the 4th harmonic
against frequency, read from the harmonics' responses, which the deconvolution places $L \ln k$ ahead of the linear
response; each level comes with the noise floor of its reading, the 2nd's drawn as the dashed grey line "noise". A
level near its floor is the measurement's noise, not distortion. The impulse plot marks each harmonic's place, and the
plot's own **Save CSV** writes the levels and floors. The harmonics need a quiet path: through a laptop's own speaker
and microphone they read their floor, and the stepped sine reads the harmonics 12 to 18 dB lower
(`notes/framework/framework_plan.md`, Section 46; `notes/framework/interfaces.md`, Section 13.3).

For any complete impulse measurement, the foldable **Room acoustics** panel shows ISO 3382 parameters broadband and in
octave bands (63 Hz to 8 kHz inside the measured band): EDT, T20, T30, curvature, C50, C80, D50, Ts, and INR from
Lundeby-truncated Schroeder backward integration, together with the selected band's energy decay (Schroeder) curve and
**Save CSV**
(`notes/framework/framework_plan.md`, Section 47; `notes/framework/interfaces.md`, Section 13.4).

Under it, the foldable **Speech intelligibility (STI)** panel gives the speech transmission index of IEC 60268-16 from
the same impulse response: the STI with the speech and noise levels at the listener, the STI of the response alone, a
row per octave from 125 Hz to 8 kHz and each octave's modulation transfer, with **Save STI**. **Levels…** sets where the
levels come from: the speech from the standard's speech spectrum at a dB(A) level, typed or measured with the test noise
playing (the Generator's periodic noise with Spectrum Speech, IEC 60268-16, its band 89.1 Hz to 11.22 kHz); the noise
none, typed, measured with the system silent or analysed from a recording. Masking and the hearing threshold need the
response input's sound pressure calibration; without it they are left out and the panel says so
(`notes/framework/framework_plan.md`, Sections 106.9 and 106.10; `notes/framework/interfaces.md`, Section 13.6).

A cancelled or failed run leaves the last completed result available. The [FRA archive](../notes/framework/scripts_archive/fra/README.md)
contains the development checks and records.

## The Sweeps page

Open [Sweeps](http://127.0.0.1:8765/sweeps) from any page's header. It steps the test signal's level, its frequency,
or both as a grid, and measures each step: the fundamental and harmonics 2 to 10 read coherently by the engine's
demodulator (code 97), THD+N, the noise and the SNR from the block's spectrum, and for two tones (SMPTE, DIN, AES17,
CCIF) the intermodulation. The stimulus is tone 1, or a twin tone played on the Generator page's Input 2 row; its own
settings come back when the sweep ends. Set the levels, one frequency or a range, the settling time and the dwell,
the raw or the filtered input, a reference input (the device's input voltage) if wired, and the stop rules (the
input clipping always; a THD+N limit, a compression limit, an output voltage or power limit checked before the
start), and press **Run**. The plots show the quantities chosen in **Plots…** against the generator's level, the
received level, the reference level, the power into a load or the frequency, one curve per inner sweep; the readings
beside them give the compression point, the level at a THD+N, the least THD+N, the dynamic range and the largest
level before clipping. **Save CSV** writes the points and the readings. Details: interface note, Sections 26.3 and
26.4.

The Meters page's **Harmonics** box shows each channel's coherent harmonic readings of a tone (its level, phase, THD
and harmonics 2 to 5); the engine computes them only while the box is ticked and a Meters page is open (Section 26.6).

## The impedance page

Open [Impedance](http://127.0.0.1:8765/impedance) from any page's header. It measures a two-terminal device behind a
reference resistor $R$: input $U_1$ on the driven end, input $U_2$ on the node between $R$ and the device, the device to
ground for low impedances (the series mode) or $R$ to ground for high ones (the shunt mode). The plan is
[impedance_plan.md](../notes/framework/impedance_plan.md); the messages and routes are in `interfaces.md`, Section 13.1.

- **Fixture:** the mode with its connection drawn, the inputs, input 2's type (marked unused while the step that measures
  input 2 is used), the outputs, the drive level and $R$ (a resistance alone, with a capacitance in parallel or an
  inductance in series).
- **Calibration:** the load standard's value, then the thru, the open, the short and the load, each a stepped sweep
  with the same settings as the device's, with its age, the parameter it found and a warning when it looks wrong or
  was measured with other settings. Any step may be skipped; the correction's equation below greys the skipped terms,
  defines every symbol with its value at the cursor, and a warning names what the result then leaves out.
- **Sweep:** Measure device, then $|Z|$ and phase (the uncorrected result dashed), the representation chosen, the
  complex plane and every quantity at the cursor; flagged points are open circles. Save CSV, Save ZMA and Snapshot.
- **Spot frequency:** a tone and lock-in demodulators 7 and 8 give a live corrected reading with its mean and spread,
  a strip chart of one quantity over 30 s to 1 h, and the readings as CSV.
- **Calibration sets:** saved in the data folder's `impedance_sets`, loaded (optionally keeping the present thru),
  exported and imported as JSON files.

## The page

- **Every page** has the same header, in one row: links to the pages with the current one marked, Stop output at the
  right, an "Output: …" indicator while something plays, and the acquisition summary with the messages next to it
  (the status line, "Input clipping" or "Output clipping" for 5 s after an overload, the recording, Stop output's
  reply), each only while it has something to say. Folded panels, minimized plots and similar choices are kept across
  reloads (`notes/framework/interfaces.md`, Section 8.3).
- **Cursor readouts**: the pointer over the scope, the spectrum or the spectrogram shows the coordinates and each
  trace's value in the strip above the plot area, right of the y unit.
- **Input** and **Output**, first in the sidebar: a device dropdown each, from the engine's list of endpoints, and a
  mode (input: shared and raw, shared with Windows' processing, or exclusive; output: shared or exclusive), so the
  engine reopens its input or output on another device or in another mode while it runs. Changing the output stops
  the tone and the sources, so the page asks first when one plays. When Windows applies an effect such as noise
  suppression to a shared input, the Input panel opens with a warning and the ways out (the raw input, exclusive
  mode, Windows' sound settings, and, on a device without a raw input, switching the enhancements off with your
  consent, put back when the engine closes); otherwise each panel is folded to its device and mode
  (`notes/framework/interfaces.md`, Sections 17.3 and 17.6).
- **Display**: which of the three plots are shown (a hidden plot is not sent by the gateway), with a tickbox per input
  channel beside Scope, in the trace's colour, that hides the channel's scope trace (it then also leaves Auto's
  vertical range and the persistence picture; its trigger stays; kept in the browser; until a box is ticked, a stream
  with more than two channels shows channels 1 and 2, framework_plan.md, Section 68; the scope names
  the channels it draws at its top left in their colours, as the Lock-in page's strip chart does), and one beside
  Spectrum that hides the channel's spectrum, in the octave bands too (the cross-spectrum row keeps its own box,
  Cross; the cursor's readout keeps every channel, the largest-tones line lists the channels shown, and the
  Measurements tables show the channels either plot shows; kept in the browser; the spectrum names the
  traces it draws, the cross-spectrum included, at its top left in their colours), the frequency axis of
  the spectrum and the spectrogram (logarithmic or linear) with its lowest frequency (Auto: 20 Hz logarithmic, 0 Hz
  linear; or 10 Hz to 1 kHz) and its highest (1 to 20 kHz, or half the rate, the default; none above half the rate is
  offered), and Hold, which stops all traces.
- **Window controls**: each plot panel has the Windows caption buttons. Minimize folds the panel to its title and
  keeps it receiving data, so the spectrogram's history goes on growing; Maximize gives the panel the whole plot area
  while the others keep running unseen; Close stops the gateway sending that plot (the Show boxes reopen it).
  Only the spectrogram keeps data in the page that a close would lose, so closing it asks first.
- **Scope**: computed by the engine. Time span from 1 ms to 1 s, vertical range, trigger mode (auto, normal, free
  running), trigger position (0 to 100 % of the span before the trigger) and holdoff, and the engine's four trigger
  types, each with its own fields: an edge (channel, rising, falling or either slope, level, hysteresis), a window (the
  signal leaves or enters the band between two levels), a pulse width (a pulse above or below the level that is shorter,
  longer, inside or outside two widths), and the generator's tone (a trigger phase, and the output-to-input offset in
  frames), which keeps a response standing still however noisy it is. In free-running mode the trigger's fields are
  hidden. The trigger crossing is located between frames, so the trace does not jitter by a frame. One button stops and
  runs the scope, and Single takes the first trigger after it is pressed (in free-running mode the first trace) and
  stops. Spans longer than two frames per pixel come as minimum-maximum pairs per pixel. **Draw** chooses how a trace is
  drawn: Auto, the default, draws the band-limited waveform between the samples wherever they come, up to two frames a
  pixel, from 20 frames the engine sends beyond each end of the span; Auto and dots marks the samples on it, Lines joins
  them with straight lines and Dots shows them alone (`notes/framework/interfaces.md`, Section 9.13). The settings are
  shared by every page of one gateway. **Persistence** draws, instead of the newest trace, a picture of every trace the
  engine takes, as a digital-phosphor oscilloscope does: each pixel as bright as the traces pass through it often, so
  that a rare glitch or a jittering edge stays visible. Its length is 8, 32 or 128 traces, 0.5, 2 or 10 s, or infinite;
  it counts each pixel once per trace or the time the waveform spends there (per sample); it is coloured in the
  channel's colour or with the spectrogram's colour map; Clear persistence starts it again, as does a change of the
  scope's span or trigger position, of the vertical range or of the plot's size, while a change of the trigger or the
  trigger mode keeps it (`notes/framework/interfaces.md`, Section 24).
- **Spectrum**: computed by the engine. FFT length from 1024 to 262144, window (flat top, Blackman-Harris with 7 or
  4 terms, Hann, rectangular), overlap (none, 50, 75 or 87.5 %), bottom of the dB scale. The scale is dB relative to full scale with a full-scale sine at 0 dBFS. Averaging, with the rules of
  the engine's spectrum: linear until stopped, linear over a number of FFT frames (segments) or a duration, after
  which the average is complete and stays; exponential with a time constant in FFT frames or seconds; peak hold; or
  the latest FFT frame only. Restart drops the average, Stop keeps it and adds nothing, Continue adds again. The line
  under the buttons shows how many FFT frames are in the average and how much data they span. Below it the largest
  tone of each channel is shown with its frequency and level; the level is taken from the power in the window's main
  lobe, so it does not depend on where the tone falls between bins.
- **Cross-spectrum**: with two input channels carrying the same signal (for example a device's output split to both
  inputs), the averaged cross-spectrum of the pair is drawn as a third trace. Noise that the two channels do not
  share falls in it by 5 dB for every tenfold more FFT frames (10 dB after 100, 20 dB after 10 000), while what they
  share stays: the signal, but also crosstalk and the noise of a voltage reference, clock or supply common to both
  channels of the converter. The real part (preferred) is unbiased by the uncorrelated noise but needs the signal in
  phase on both channels; the magnitude does not, but keeps a bias. The method and the requests it makes to the
  engine are in `notes/framework/interfaces.md`, Section 14.
- **Spectrogram**: input channel, FFT length (256 to 16384), window, overlap (none, 50, 75 or 87.5 %), orientation
  (waterfall: frequency across on the same axis as the spectrum, newest row at the top; classic: time across with the
  newest row at the right, frequency up), history (5 to 60 s), colour map (viridis, magma, inferno, cividis, plasma,
  turbo) and the
  colour scale in dBFS, with a labelled colour bar. A row is one windowed FFT segment in dBFS; above 100 rows per
  second consecutive segments are averaged into one row. A break in the input is marked by a short tick on the time
  axis. The page keeps the rows as they come, so a change of orientation, colour map or scale repaints the whole
  history.
- **Measurements**: for every input channel, from the trace shown: the DC value, the rms and ac rms values and the
  rms level in dBFS, the largest and smallest value, the peak-to-peak value, the crest factor and the frequency; from
  the spectrum shown, in a band (20 Hz to 20 kHz by default, in a folded box with the number of harmonics): the
  fundamental's frequency and level, THD, THD+N, SINAD, SNR, ENOB referred to full scale, the noise as an rms level
  and as a density, and harmonics 2 to 5 in dBc. Noise, SNR and THD+N next to a strong tone call for the 7-term
  Blackman-Harris window, whose sidelobes stay far below the noise (the definitions and the checks are in
  `notes/framework/interfaces.md`, Section 18).
- **Signal sources**: eight source numbers besides the tone, each started, changed and stopped with one button and
  playing together: band-limited square, pulse, triangle and sawtooth waves; white noise (Gaussian or uniform) and pink
  noise; exponential, synchronized and linear sine sweeps, once or repeated; periodic noise in a band on the bins of a
  period; a multitone of up to four tones on the bins of a period, with Schroeder, random or zero phases (the engine
  reports its crest factor); a maximum-length sequence; and DC. Only the fields of the chosen kind are shown. Levels are
  in dBFS, a peak value for the waves, sweeps, multitone tones and sequences and an rms value referred to a full-scale
  sine for the noises; the engine holds every level at its limit. A changed setting of a playing source is applied at
  once, with a cross-fade. A folded box gates a source in bursts (an on time in every period). A stopped sweep
  finishes the sweep in progress.
- **Tone generator**: frequency, level in dBFS (peak), output channels, Start and Stop. A change of frequency while the
  tone plays is phase-continuous; a change of level or channels cross-fades. The engine holds the level at its limit
  (0 dBFS, full scale, by default; lower with the engine's `--limit-dbfs`) and reports the level it applied. Stopping the gateway with Ctrl+C switches the tone off; if the
  gateway ends without doing so, the engine switches the tone off at its next check of the clients (once a second),
  and if the gateway hangs, after three seconds without its heartbeat.
- **Save CSV and Snapshot**: each plot's Save CSV link downloads its current result with its settings (the scope as
  the input's samples of the trace shown, at full rate); Snapshot, in the Display panel, keeps every result with all
  settings, listed on the Files page.
- **X–Y**: the scope's X–Y button opens a window of its own that draws one input against another, sample by sample,
  from the scope's traces: equal scales (1:1) or independent ones, auto or by-hand ranges, lines or points, with the rms
  of each axis and their correlation, with x and y scale controls in its heading (Auto, or ± a 1-2-5 value; on equal
  scales the two act as one). While it is open the main page asks for every frame of the span, which comes whole up to
  131 072 frames (2.7 s at 48 kHz). Its Persistence panel shows the engine's colour-graded picture of every frame of
  the stream at any span, faded over 0.5 s, 2 s or 10 s or kept, in the Y input's colour or a colour map: On holds the
  axes where they are, so that the picture builds up, Clear fits them afresh and starts the picture again, and Off
  ends it. It closes with the main page (`notes/framework/interfaces.md`, Section 33).
- **3D waterfall**: the spectrogram's 3D button opens a window of its own that draws the spectrogram's rows one behind
  another in an oblique view, as the SR785's waterfall: the newest slice at the back, at the top right, and each older
  one a step of whole pixels toward the front, at the bottom left. Its Slices panel sets the slices (20 to 200), one
  slice every 1 to 20 rows, the angle (0° to 60°) and the share of the height a slice takes; its Look panel draws the
  slices filled or as lines with the hidden parts removed, in the channel's colour or by level through a colour map, on
  a logarithmic or linear frequency axis over the main page's range, with levels in dB or as linear amplitudes (FS, V or
  Pa), and a floor below which levels lie at the baseline. Its Ranges panel sets each axis's from and to: the
  frequencies (x; the main page's range by default), the levels (y; the same values as the Top and Bottom lists, whose −
  and + step through 20 dB) and the slices' ages (z; part of the stack). While it is open the main page asks for the
  spectrogram's rows even with the spectrogram unticked, and fills the stack from the rows it keeps. A new slice moves
  the picture one step and is drawn behind what is there, so that it costs one copy and one line whatever the count.
  Where WebGL draws (Settings, 3D drawing; Automatic takes it where the browser draws WebGL on a graphics
  processor), every slice is drawn again at each frame from levels kept on the graphics processor, and the Look panel's
  View can show the stack in perspective, a box turned by dragging while the gimbal button in the plot's heading is on.
  It closes with the main page (`notes/framework/interfaces.md`, Section 35).
- **Engine and events**: the devices and formats, the counters of the input stream (gaps, discontinuities, repeated
  packets and the others), and the newest engine events.

## The Files page

`http://127.0.0.1:8765/files`, linked from every page's header, holds what is kept on disk, after Zurich
Instruments' LabOne (its plots' Save CSV, its history lists and its File Manager; `notes/framework/interfaces.md`,
Section 8.2).

- **Record**: starts the recorder (`recorder.exe`, a process of its own that outlives the gateway) for
  the input, the output or both, until stopped or for a set time, from up to the ring's length before the start, into
  the data folder, optionally up to a size; before the start it shows the data rate, the size, the free space and how
  long it lasts, and a recording that would not fit is not started; when a recording ends it can also be saved as WAV
  or HDF5; lists the recordings that run with their length so far, missed frames and queue and a Stop button
  each. The settings sit in a folded box whose summary states them.
- **Snapshots**: Take a snapshot keeps every result with all settings; the newest 20 stay in a list with Save and
  Discard, and each is saved to the data folder at once unless that is switched off, as CSV files with the settings as
  JSON and one HDF5 file.
- **Current results as CSV**: a link for each result the gateway has now, including the lock-in's history (the
  newest X and Y of the demodulators that are on, kept even while no page shows the lock-in, for a length the lock-in
  page sets, 600 s at the start) and the meters' newest interval.
- **Data folder**: the recordings (per stream its length, rate and channels, a WAV link that exports first if needed,
  an HDF5 link that exports first if needed, a zip of the raw files, Delete) and the saved snapshots (each file, a zip, Delete). Downloads go to the browser's
  download folder. Delete asks first and removes the files from the disk.

## The generator page

`http://127.0.0.1:8765/generator`, linked from the main page's header, shows the block diagram at the left and the
preview at the right (`notes/framework/interfaces.md`, Section 8.1).

- **Rows** (`notes/framework/interfaces.md`, Section 25.5): at first only the tone generator, and the FRA excitation
  at the bottom; **Add** below the last row adds a sine on a free tone slot (Tone 2 to 4), or else a free source slot
  (Source 1 to 8) with its kept settings, and opens its settings; it is disabled, with the reason behind an
  information icon, when every slot has a row. An added row's × stops it, switches its filter off and hides it. A slot
  that plays or has a filter is always shown. Each row has an On box, a Settings button and a line that says what it
  plays. Settings opens the block's settings beside the diagram, in a dialog that is not modal, so the diagram and the
  preview stay in use while it is open; Close or Escape shuts it. A changed setting is sent at once: a playing block
  changes with a cross-fade, a stopped one keeps it for its next start. The Kind list of an added row offers Sine and
  the source kinds: choosing Sine for a source, or another kind for a tone, moves the row to a free slot of the other
  sort with its frequency, level, phase, outputs and filter, and the row takes that slot's name.
- **Routing**: a bus per output channel with a check box where each block's wire crosses it; ticked, the block plays
  on that output. A block keeps at least one output (its On box switches it off). The wires of what plays are drawn in
  the accent colour, through the sum and level limit (with the count of clipped samples) to the output device.
- **Preview**: the trace and the spectrum of the frames the engine hands the device, after the sum and the limit,
  read from the engine's output ring only while a generator page is open; a folded box sets the span, the trigger (a
  rising edge on an output, or free running), the vertical range, the FFT length (32768 points at first), the window,
  the averaging and the
  axes (the spectrum from 100 Hz to half the rate and from 0 to -150 dBFS until another lowest frequency (Auto, 10 or
  20 Hz), highest frequency (10 or 20 kHz) or bottom is chosen), and which outputs each plot shows ("Output in time
  shows", "Output spectrum shows": a box per output, outputs 1 and 2 until a box is ticked, kept in the browser;
  `notes/framework/framework_plan.md`, Section 68.3); a table gives, per output either plot shows, the rms, peak, crest
  factor, DC, frequency and the strongest tone.
- **Filters** (`notes/framework/interfaces.md`, Section 25): each row's filter box, between its block and the buses,
  reads "No filter" or the active blocks in short with their sections, taps and delay, and "(not loaded)" when the
  engine does not have the filter. A click on it opens the filter editor (`genfilter.js`) beside it, a dialog of its
  own that is not modal: the blocks in order (high-pass and low-pass of the input filter's families, peaking, notch, low and high shelf, a graphic
  equaliser of octave or third-octave bands, a linear-phase FIR from a wanted response), each with its fields, Bypass,
  Up, Down and Remove; the magnitude, phase (less the FIR's constant delay) and group delay of the blocks being edited;
  and Apply, Revert, Off and Close (or Escape). The gateway designs the filter at the output's rate
  (`gateway/src/genfilter_design.cpp`) and loads it into the engine (codes 93 to 95: the sections, the taps eight at a time,
  then apply; code 96 removes it). What plays in the slot plays through it, measurement runs included, and nothing
  divides it out; a level set is the level before the filter. After a new engine, output stream or sample rate the
  gateway loads every slot's filter again, designed for the new rate.

The editor sends `{type: "genfilter", slot, action, blocks}` with `slot` one of `tone0` to `tone3`, `source0` to
`source7` and `fra`, and `action` `preview`, `apply` or `off`. A preview is answered to that page alone as
`{type: "genfilter_view", slot, fs, output, ok, summary, sections, parallel, taps, delay_ms, streaming_ok, problems,
f, mag_db, phase_deg, gd_ms}` (the plots on 600 points from 10 Hz to 0.45 fs; `output` false when there is no output
stream and the design is made at the rate seen last, or 48 kHz); a refused design has `ok` false and its reason, naming
the block, first in `problems`. The state's field `generator` holds `filters`, per slot with a filter its `blocks`,
`summary`, `sections`, `parallel`, `taps`, `delay_ms`, `streaming_ok` (false above 1023 taps: noise and sweeps refuse
it), `message`, `loaded` (the engine has it for the present output), `fs` and `in_engine` (the slot's bit of code 43),
and `filter_messages`, the last reply per slot.

The rows go to the gateway as `{type: "generator_rows", action, slot, kind}`: `add`, `remove` with the row's `slot`, or
`convert` with the row's `slot` and the `kind` chosen (`sine` or a source kind). The gateway answers the asking page
with `{type: "generator_rows_reply", action, ok, slot, from, message}` (`slot` the row's slot afterwards, whose settings
the page opens), and its state's field `generator` holds `rows` (the slots shown, in order), `added` (the rows added)
and `engine_slots` (the slots whose bit of code 43 is set).

Settings are shared by every page of one gateway, so a generator page beside the main page shows the same sources.
The gateway gives every page its own queue of messages and never waits for one: a page that stops reading misses
only its own messages and is closed after 5 s.

## The Meters page

`http://127.0.0.1:8765/meters`, linked from every page's header, shows readings as small panels in a grid
(`notes/framework/interfaces.md`, Section 19). The engine computes the meters on every frame of every input channel
and publishes one row per channel at each update interval; the gateway forwards them.

- **Panels**: each shows one reading of one channel in a large number with its unit. The gear button opens its
  settings (channel, unit, the weighting and time weighting of a sound level, digits, a line of the recent history),
  the cross closes it, and dragging moves it. The layout and the interval are kept by the browser.
- **Readings**: RMS and AC RMS (dBFS, a full-scale sine reading 0 dBFS, or FS), DC, maximum, minimum, peak to peak,
  peak and peak hold, crest factor, and the sound level with A, C or Z weighting and Fast, Slow, Leq or the largest
  Fast level, all from the engine; the peak frequency, THD, THD+N, SNR and the frequency from crossings from the
  gateway's measurements, which follow the main page's spectrum and scope settings.
- **Toolbar**: Add meter (channel and reading), the update interval (50 ms to 1 s), Peaks (a gear: the peaks read from
  the samples, from a parabola through them, or from four points a frame and a parabola, the default; while they are not
  the samples', the six peak readings are named True peak and the like, and a Peak panel shows OVER for an interval
  whose true peak exceeds full scale while no sample reached it), Reset Leq and holds, Default panels (RMS, LAF, peak to
  peak and peak frequency of channel 1), Snapshot (every result, listed on the Files page), Save CSV (the meters' newest
  interval, a column per input channel), and a line with the channels, the interval and the time Leq has integrated.
- **Trend plot** (bottom, folding): chosen readings against time. Add a trace with its own controls or a panel's
  Add to trend button, remove it with the cross by its name; up to six traces on at most two axes (one per unit),
  over the last 30 s to 1 h. The browser keeps an hour of values per trace; Clear empties them and Save CSV
  downloads them.
- **Histogram of the samples** (bottom, folding): every sample of each input channel sorted into 64 to 4096 bins over
  full scale or a symmetric span (Fit picks the smallest that holds the mean and six deviations), counted while the
  panel is open, until cleared or over the last second or ten seconds; counts, probability density or cumulative
  distribution on a linear or logarithmic axis, each channel's normal curve, a table of the samples' statistics (mean,
  deviation, RMS, smallest and largest, skewness, excess kurtosis, the samples below and above the range and at full
  scale), Hold, Clear and Save CSV. The gateway counts (`notes/framework/interfaces.md`, Section 29).

The levels are in dB relative to full scale until the toolbar's Units choice asks for physical ones (the Calibration page below). The A and C filters follow the analytic
curves within 0.7 dB up to 12.5 kHz at 48 kHz and within 0.16 dB at 96 kHz; at 48 kHz they read 3 dB low at 16 kHz.

## The Calibration page

`http://127.0.0.1:8765/calibration`, the ninth link in every header, makes the calibration in physical units (`notes/framework/interfaces.md`, Section 22; plan, Section 29). A calibration holds for one state of the interface, one setting of its gains, knobs and modes; the program does not read the interface's controls. Each panel's information icon explains its steps.

- **Outputs**: per output a tone at the calibration frequency and a chosen level, the DMM's reading at the connector, and Set K, which gives K_out = √2 V/a in V/FS.
- **Inputs**: per input Read (the tone's level from a block of the raw input, in the third of an octave round the calibration frequency), the DMM's reading across the input and Set K (K_in = V/x_rms); for a microphone, a calibrator's level with its reading, or the microphone's sensitivity, giving the level in dB SPL of a full-scale sine.
- **Response curves**: per input the latest single-channel FRA result through a loopback cable, a CSV file or a microphone's correction file (REW's format), each shown first as a preview with the equaliser it would give, and applied only with Apply (Discard drops it); a small curve per row; outside the curve's range the correction tapers to 0 dB or holds the edge value; an optional boost limit; a plot of the curves, the results with their equalisers applied, the targets and the equalisers, in gain and in phase, with a Show list choosing which.
- **Compensation**: on or off, and the tolerance. The gateway designs each input's IIR equaliser (shelving and peaking biquads, normalised to 0 dB at the calibration frequency) and loads it with the input filter, so the scope, the spectra and the meters read the compensated input; it corrects the lock-in and the FRA results on the raw input.
- **Calibration file**: name, calibration frequency (1 kHz by default), instruments and note; New, Save, Load and Delete; CSV export and import of the factors and the sound-pressure offsets. The files are in the data folder's `calibration` folder.
- **Windows volume**: each stream's level and mute. When they differ from the calibration's, the pages that show physical units warn.

Every other page keeps full-scale units until its **Units** choice asks for volts (dBV or dBu) or sound pressure (dB SPL and Pa). The browser keeps the choice per page, and a channel without the factor it needs stays in full scale and says so. `units.js` holds the choice, the conversions and the volume warning for all the pages:

- **Scope and spectrum**: the scope's traces, cursors and waveform measurements in V or Pa (times the factor); the spectrum with its octave bands, the spectrogram and the measured levels in dBV, dBu or dB SPL (plus the offset); the noise density, whose 0 dB is 1 FS rms in 1 Hz rather than a full-scale sine, in dBV/√Hz (plus $20 \log_{10} K$) and V/√Hz; a cross-spectrum takes the mean of its two channels' offsets. The vertical range, the spectrum's bottom and the spectrogram's colour scale keep their places in their lists and read in the new units; the trigger's fields stay in FS, as the engine takes them, with their lines drawn in the axis's units.
- **Generator**: the levels of the tones and sources shown and typed in dBV or dBu and in volts at the connector, each block by the first output it plays on, with a warning where its outputs' factors differ; a sine or a noise in V rms, a triangle, sawtooth or sequence in V peak and a square or pulse in V peak to peak, each with its rms beside it (the ideal waveform's; the band-limited one played is lower, by about 1 % at 1 kHz for a square); what the page sends stays in dBFS and FS, and a field left as it was goes back exactly; the output preview converts once every output has a factor.
- **Lock-in**: the readouts, the statistics and the three plots: X, Y and R in V rms (dBV, dBu) or Pa (dB SPL) through each demodulator's factor $K_\mathrm{in} H_\mathrm{eq}(h f_r)$ from the snapshot's `cal`, the phase turned by its argument; a demodulator without a factor stays in FS rms, ratios stay ratios; the fast demodulators, the PLL's amplitude and the controller stay in FS and say so. The standard deviations assume no covariance of X and Y, which the snapshot does not give; that is exact without an equaliser.
- **FRA**: the gain in V/V (plan, Eq. 82) or, for a microphone input with its full-scale SPL, in Pa/V, the impulse response scaled alike, and a missing factor leaving it in FS/FS; the loop margins found on the gain in V/V once both factors are known, since a loop gain is a ratio of voltages; the level sweep's axes at the connectors in dBV or dBu (dB SPL for a microphone) and its stimulus levels typed in them; phase, group delay, coherence and distortion unchanged.
- **Meters**: the panels and the trend in V, dBV, dBu, or Pa and dB SPL: linear readings times the factor, levels referred to a full-scale sine plus the offset; a peak (Peak, Peak hold) reads as its value in V or Pa, never in dBV, and in dBFS only in full scale; ratios, THD and frequencies stay. The trend keeps its values in FS and converts them when drawn, so a new factor redraws the past too; its axes are grouped by the unit shown.

Values in volts and pascals show with SI prefixes (mV, µV, nV/√Hz, mPa), one per axis or table row, held while a reading dips just below a decade; fields typed in volts and every export stay in V and Pa. The exports (each trace's CSV and the snapshots) keep their full-scale columns and gain columns or rows in physical units where the calibration has the factor: `ch1_V` and `ch1_Pa` for the scope, `ch1_dBV`, `ch1_dBu` and `ch1_dBSPL` for the spectrum, rows such as `rms (V)` and `L_AF (dB SPL)` for the meters and the measurements, `gain_v_db` and `gain_pa_per_v_db` for the frequency response, `x_v`, `y_v`, `r_v` for the lock-in; each trace's info names the calibration and its factors (`scm_client/calexport.py`).

## Checks

**The live checks need a pass-through from the output to the input.** Most of them play a tone on the output and look
for it on the input: connect output 1 to input 1 with a cable, split with a Y-cable to input 2 as well, at a loop gain
of at least -40 dB at 1 kHz that does not clip the inputs. The checks written for a laptop also work through the air
from its speakers to its microphone in a quiet room. Without a pass-through the checks that look for the tone fail,
which is the missing loop and not a fault of the program; `BUILDING.md`, "Checks that need a sound card", lists which
checks need what.

Build the optional `layout_dump` target before running the layout check from the repository root.

```powershell
Push-Location engine
cmake --build --preset msvc-release --target layout_dump
Pop-Location
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\layout_check.py
```

compares every size, offset and layout version in `scm_client/layout.py` with what `layout_dump.exe` prints from the
compiled headers.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\processing_checks.py
```

checks the spectrum (levels of bin-centred and off-bin sines, agreement with `scipy.signal.welch`, segments dropped at
a break), the averaging rules against a direct computation (a linear average of a count or a duration, exponential,
peak hold, latest, stop and continue), the cross-spectrum (agreement with `scipy.signal.csd`, a common tone, and the
fall of uncorrelated noise by 10 dB from 4 to 400 FFT frames), the scope (trigger at both slopes, trigger position, holdoff on bursts of pulses, Single and Stop), the
spectrogram rows (their number and interval, levels, averaging of fast segments, flags at a break), the measurements
(a sine with DC; a tone with second and third harmonics and white noise, whose THD, THD+N, SNR, noise and ENOB are
known), and the reader
(data across the end of the ring, missed frames when the reader falls behind, pieces around gaps and
discontinuities), on synthetic data.

```powershell
node frontend\checks\page_logic_check.js
```

runs `colormaps.js` and `app.js` in Node against a stand-in for the browser's document, canvas and WebSocket, feeds
them the gateway's messages, and checks that the spectrogram paints the colours of its colour map, repaints on a change
of orientation or colour map, that the scope's actions and the views reach the gateway, that each trigger type and
source kind shows only its own fields and sends them, that the measurement tables fill, and that the folded boxes
state what is in force. No browser is used.

```powershell
node frontend\checks\zoom_logic_check.js
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\zoom_render_check.py
```

check the zoom of the plots (interfaces.md, Section 9.8). The first runs `plot.js` in Node against stand-ins: the
conversions between pixels and values, the four rules of the rectangle, equal scales, the shared x, Undo, Home,
Escape, the buttons alone and shared, the click after a rectangle and the grids of any range. The second starts no
engine or gateway: it serves the pages itself, opens them in a headless Microsoft Edge with a fresh temporary profile,
gives the FRA, Filters, Impedance, Calibration and Sweeps pages, the generator's filter editor, and the main page's
scope, spectrum and slices, the Meters trend and histogram, the Impedance strip chart and the lock-in's plots made-up
results and data, drags rectangles over their plots with the mouse, checks each view against its rectangle within
1 px and that a streaming time holds still while zoomed, and saves screenshots (in a new temporary folder, or `--out`;
`--pages` runs some of them).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\page_render_check.py
```

starts the engine and the gateway, opens the page in a headless Microsoft Edge with a fresh temporary profile, and
drives it over the DevTools protocol: a tone from the speakers, the cross-spectrum, both spectrogram orientations, a
linear average of 20 FFT frames, and the window controls (a minimized spectrogram keeps storing rows, a maximized
panel hides the others, a closed scope gets no frames until it is reopened). It fails on any JavaScript error and
saves a screenshot after each step; `--silent` plays nothing.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\engine_results_check.py --silent
```

starts its own engine and talks to it directly: the engine's spectrum (7-term window, a linear average of 8 FFT
frames) against the reference code on the very frames the engine used, read back from the input ring (they agree to
the 32-bit floats of the result, about $10^{-5}$ dB), the cross-spectrum row likewise, and the scope's values against
the ring's frames (equal). Without `--silent` it also plays a tone and checks the edge trigger, the generator trigger
(successive traces stand still), the measured frequency, and the sources through the room: a square wave and its third
harmonic, a multitone's lines, pink noise and a maximum-length sequence raising the floor, and a sweep played once
ending by itself.

```powershell
node frontend\checks\generator_page_check.js
```

runs `plot.js`, `genfilter.js` and `generator.js` in Node against stand-ins for the document and the WebSocket,
feeds them the gateway's messages and checks the diagram (boxes, routing, wires), the messages the controls send, the
dialogs (not modal, placed beside the diagram, Escape), the rows (one at first, Add, remove, a change of kind both ways
and its refusal, Add disabled when every slot has a row), the filter boxes and the editor they open, the preview's
drawing and readout, and a gateway without an output stream.

```powershell
node frontend\checks\genfilter_page_check.js
```

checks the filter editor of a generator source without the engine and without sound (the gateway's designs and
messages are checked by `gateway/checks/gen_check`). It runs `genfilter.js` in Node and checks the editor: its dialog and information icons, opened without being modal and shut by Close and Escape, blocks of every
kind added, edited, bypassed, moved and removed, the preview, apply and off messages with the slot's name, a view
drawn, the filter boxes' text, Revert, the FRA's slot held during a run, the coefficients block (taps pasted, zeros
and poles as MATLAB shows them, a line that cannot be read, sections with scale values, a design without a constant
delay), and the pages' markup (no filter lines in the dialogs or on the FRA page).

```powershell
node frontend\checks\coeffparse_check.js
```

checks the parser of imported coefficients (`coeffparse.js`; interfaces.md, Section 32) on the forms other tools
write them in (SciPy's and NumPy's printouts, Python lists, MATLAB's matrices and exported files, CSV files with commas
or semicolons, complex numbers as Python and MATLAB write them), what it refuses, its limits, and the editor's text
read back to the same numbers.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\generator_render_check.py
```

renders the generator page in a headless Microsoft Edge with a fresh temporary profile against a stand-in gateway that
sends synthetic messages (no engine, nothing played), checks that every routing box sits on its crossing and that no
block's text overflows, checks the filter boxes' curves (drawn from the stand-in's previews, which come from
`scm_client/genfilter.py`; inside their boxes; a narrow notch reaching the bottom; nothing in the page moved by them;
a line far out of range clipped), opens a dialog, and saves screenshots.

```powershell
python frontend\checks\genfilter_curves_live_check.py
```

starts the engine (shared mode, nothing played) and the gateway, applies a high-pass and a notch at 50 Hz with Q 30
to Source 4 and asks for a preview of the applied blocks as a filter box does (interfaces.md, Section 25.5): the
preview's summary, sections and rate are the applied filter's, its grid is the 600 log points with the roots'
frequencies (the notch's null among them, at -300 dB without phase or group delay), and every point equals
`scm_client/genfilter.py`'s plots of the same blocks. Its default port is 8782.

```powershell
node frontend\checks\record_page_check.js
```

runs `record.js` in Node with stand-ins and checks the messages its controls send, the fields shown for each length,
the lists of running and finished recordings, and the error line.

```powershell
node frontend\checks\lockin_history_check.js
```

runs the lock-in page's history code (its ring buffer and `addFrames`, cut from `lockin.js`) in Node on synthetic
frames and checks that the frames come back in order with their values, that the history is trimmed to what the plots
need, that the buffer grows and wraps around, that a new stream, another rate and Clear start it afresh, and that Hold
takes no frames.

```powershell
python frontend\checks\feedback_end_to_end_check.py --delta-dbfs -12 --delta-seconds 1
```

starts the engine and the gateway, measures the offset from a noise burst, plays a tone and checks a fast demodulator
on it and the controller holding $R$ by the tone's amplitude through the room or a cable: the path gain, a step of the
setpoint up by 6 dB and back (settling, $R$ against the setpoint, the amplitude against setpoint over gain), the hold
when the fast demodulator stops, and the last amplitude kept when the controller stops. It plays sound (the burst, and
a tone of about 25 s at -30 dBFS, at most -14 dBFS); without an accepted offset it references the fast demodulator to
a fixed oscillator at the tone's frequency.

```powershell
python frontend\checks\retune_live_check.py
```

starts the engine and the gateway, plays a tone of 1500 Hz at -30 dBFS for about 30 s and checks the lock-in's live
retune (interfaces.md, Section 16.8): a demodulator retuned by 0.1 Hz keeps its filter (R does not collapse, as it does
after a Set), its phase against an untouched twin turns at -36 °/s and crosses the filter's phase at the retune moment
(no jump), a fast demodulator and a synchronous mean retuned, and the refusals; then, in a headless Edge with a fresh
profile, the Lock-in page's knob (three quick presses sending the last value) and the main page's tone level stepped by
0.01 dB and by 1e-6 FS (Section 8.8). Its default port is 8779 (port 8769 is held by Windows' own HTTP service on the
test computer).

```powershell
python frontend\checks\options_check.py --engine <engine.exe> --gateway <gateway.exe> --launcher <soundcardlab.exe>
```

runs the engine, the gateway and the launcher with option values that would crash them, reach undefined behaviour or
leave them stuck, and checks that each is refused at once with exit code 2 and a line naming the option, and that
values that break nothing are taken as before (engine/README.md, "Running"). No device is opened and no engine or
gateway starts: each run ends at its options.

```powershell
python frontend\checks\counters_reset_check.py
```

starts the engine and the gateway (the output renders silence, nothing is played) and checks the Reset counters
command: after a reset of the input's counters its packet count falls back to what arrived since while the output's
keeps rising, the same for the output, both at once, and the gateway's reply in the state.

```powershell
node frontend\checks\meters_page_check.js
```

runs `plot.js` and `meters.js` in Node against a stand-in document and checks the default panels, the messages the
page sends, each reading and unit against the meters and readout messages it is fed, adding, setting, closing and
moving panels, the history line, the trend plot (traces, axes, limits, CSV and the hour it keeps), the layout
restored after a reload, the Harmonics setting and table, and the histogram panel (the message read, the counts,
density and cumulative distribution, the normal curve, the axes, the table, Fit, Clear, Hold, Save CSV and the views).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\meters_page_render_check.py --silent
```

starts the engine (input only) and the gateway, opens the Meters page in a headless Edge, and checks that the meters
arrive at the interval set and advance with the capture, that each channel's values agree with one another, that a
panel shows the newest value as the page formats it, that a new interval and a reset reach the engine, that the
trend plot fills its traces, takes a panel's reading and draws it, and that no JavaScript error occurs; it saves
screenshots. Nothing is played.

```powershell
node frontend\checks\fra_math_check.js
```

runs `fra_math.js` in Node: the loop margins and the group delay of an integrator with a delay, of a first-order
low-pass and of an integrator with a resonance, against their formulas.

```powershell
node frontend\checks\fra_import_check.js
```

runs the FRA page's reader of a response from a file (`fra_import.js`, framework_plan.md, Section 169) in Node: an FRD
file, a file of two columns, this page's own CSV files of Save and Save norm., semicolons, more than three columns,
points out of order, repeated or without a gain or a phase, a wrapped phase, the files it refuses with their reasons,
and the history entry it makes.

```powershell
node frontend\checks\fra_fit_check.js
```

runs the curve fit's page part (`fra_fit.js`) in Node: the pole-residue form against the 35670A's own example and
against the function it stands for, the polynomial form, the frequency scale, the gain corrected when a root far above
the band is deleted, roots typed in, the synthesis, the warning for a resonance with few points in its half-power band,
and the map's s-plane mode (`polezero.js`); the fit itself is the gateway's (`gateway/checks/pzfit_check.cpp`).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\fit_band_render_check.py
```

checks the curve fit over a band on the FRA page (plan Section 146.5) in a headless Microsoft Edge without an engine or
a gateway: a zoom rectangle drawn with the mouse, From the view, a fit answered with the gateway's own reply, Add to the
list, the band's pixels, the switch for the fits outside their bands, Zoom to band and Delete taking a measurement's
fits; screenshots in a new temporary folder, or `--out`.

```powershell
node frontend\checks\nyquist_popup_check.js
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\nyquist_popup_render_check.py
```

check the Nyquist pop-up of the FRA and Impedance pages (`nyquist_popup.js`; interfaces.md, Section 9.12). The first
runs the module in Node: the marks at each decade, the view fitted to the curves and the one holding the unit circle on
equal scales, the colour maps' ends, the decades' texts and the pages' order of scripts. The second starts no engine or
gateway: it serves the pages itself, gives the FRA page made-up measurements and the Impedance page a made-up sweep,
opens both pop-ups in a headless Microsoft Edge with a fresh temporary profile, checks what they draw and read, the
cursor, the colour scale, Escape, Close and the controls kept across a reload, and saves screenshots (in a new temporary
folder, or `--out`). The pages' accessors are checked by `fra_page_check.js` and `impedance_page_check.js`.

```powershell
node frontend\checks\sweeps_page_check.js
```

runs the Sweeps page in Node against a stand-in document: the messages it sends, the curves, axes, readings, units,
the CSV, the header's link and the Plots dialog.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\end_to_end_check.py --silent
```

starts the engine (input only, shared mode) and the gateway, connects as the page does, and checks the scope,
spectrum and spectrogram messages, the rate of spectrogram rows, that a hidden view is not sent, and the scope's run
states. Nothing is played. Without `--silent` the engine also opens the output and the check plays a tone at
−36 dBFS from the speakers to the microphone for about four seconds: the level at its frequency with the tone on and
off, and after a change of frequency. With `--quiet-output` the engine opens the output but nothing is played, and
the check reads the generator page's preview of that silence (kinds 5 and 6, the readout, and that the main page gets
none of it). With `--exclusive-input` the input is opened in exclusive mode, which
bypasses the processing Windows may apply to a shared input; the output stays shared. Either way it stops the
engine with the `shutdown` command at the end.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\input_processing_check.py
```

starts the engine with a shared input that keeps Windows' processing, and the gateway, and acts as the page: it reads
the input's processing, asks for the raw input and back, checks that the system-wide switch is refused without
consent, that the engine's results follow each reopen, that the device list marks the endpoints in use, and reopens
the input by its endpoint identifier. Nothing is played. `--exclusive` adds the exclusive input, `--output` a shared
output reopened by its identifier (silent), and `--sysfx` switches Windows' audio enhancements off and back, a
setting of the system, so only with the consent of the computer's user.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\asio_switch_live_check.py
```

needs an engine built with ASIO (`build.ps1 -Asio on`) and an interface with an ASIO driver (by default the E2x2 and
its driver "TOPPING Pro USB Audio Device"; `--device`, `--driver` and `--rate` name others). It starts the engine on
the interface's Windows endpoints in exclusive mode and the gateway, and sends what the Settings dialog sends: the
driver from the input's list at a buffer size, another size from the output's list, a Windows endpoint, a buffer in
milliseconds and the default, the driver from the output's list and a mode from it, and a driver that does not exist.
It checks the streams, the replies, the device list and that the live processing follows each move (framework_plan.md,
Section 110.20). Nothing is played.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\event_console_live_check.py --rate 192000 --asio
```

checks the engine's console lines for runs of exact zeros (framework_plan.md, Section 110.21; interfaces.md, Section
34.6) on the E2x2's digital loop: through WASAPI in exclusive mode (Playback 3/4 to Loopback 1/2) and, with `--asio`,
on its ASIO driver (output 3 to input 3). It stops a tone on the loop and starts it again, and checks that the console
names the run, with its first frame and the local time of it, after the stop by no more than the loop's delay, and its
length against the time the tone was off. Only the loop's digital channels play.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\impedance_check.py
```

checks the impedance computations of the check library without the engine and without sound: simulated devices
recovered through the corrections of both modes, for every combination of skipped steps, the interpolation, the
representations, the swap check, the flags and the files (the gateway's side is checked by
`gateway/checks/impedance_check`).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\calibration_check.py
node frontend\checks\calibration_page_check.js
node frontend\checks\lockin_units_check.js
```

check the calibration without the engine and without sound: the conversions, the CSV readers and the equaliser of the
check library (within the tolerance at 48 and 192 kHz, the boost limit and the range rules kept, 0 dB at the
calibration frequency, every pole inside the unit circle); the Calibration page's panels and messages; and the lock-in
page's conversions and its X-Y plot's drawing, a trace at Y = 0 on the X axis (the gateway's procedures are checked by
`gateway/checks/calibration_check`).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\header_row_render_check.py
```

serves the twelve pages with the shared header from `frontend/web` without an engine or a gateway and checks the
header at 1600, 1440 and 1280 px (interfaces note, Section 8.3): one row; a status message alone, then every message at
once, leave the header's height, the links, the summary's right end, Clear, Settings, the output indicator and Stop
output where they were; with a status message alone the summary's text is whole and the status sits next to it; with
every message none lies over the links. It prints the room the status line gets. Screenshots of the main page's
header go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\lockin_xy_axis_render_check.py
```

serves the lock-in page from `frontend/web` without an engine or a gateway, holds demodulator 1 at X = 0.1 FS, Y = 0
and demodulator 2 at X = 0, Y = 0.05 FS, and measures in the X-Y canvas's own pixels, at display scales of 1, 1.5 and
2 and two window sizes, that each point's centroid and that of its axis line agree within a fifth of a device pixel
(interfaces note, Section 9.8). Magnified screenshots of the plot's middle go to `--out DIR`.

```powershell
node frontend\checks\line_snap_check.js
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\grid_lines_render_check.py
```

check the lines the pages draw at values (interfaces note, Section 9.2, item 7). The first runs `lineAt` from
`plot.js` in Node, and checks that `lockin.js` holds the same text. At display scales of 1, 1.25, 1.5, 2 and 3 each
line must lie within half a device pixel of its value, on average on it, and be crisp at a whole scale; the old rule,
for comparison, put lines half a CSS pixel below or right on average. The second serves the main page and the X-Y
window without an engine or a gateway. It measures in the canvases' pixels, at display scales of 1, 1.5 and 2, that a
scope trace at 0 FS lies on the zero line, a spectrum level of -60 dBFS on its grid line and an X-Y trace along
Y = 0 on the X axis, within 0.6 device pixels. Magnified screenshots go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\kept_margins_render_check.py
```

serves the main page and the X-Y window without an engine or a gateway and draws each plot that keeps its axes (the
scope, the spectrum, the X-Y window) once with its margins painted afresh and 150 times more with the same axes, at
display scales of 1, 1.25, 1.5 and 2. The sliver of device pixels within one CSS pixel outside the plot area's top and
left edges must look the same after the 150 draws as after the one, within 2 of an RGB distance, so that no stroke
piles up in the margins between their repaints (interfaces note, Section 9.9; framework plan, Section 152). Magnified
screenshots of the scope's top left corner at a scale of 2 go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\plot_tiles_render_check.py
```

serves the pages without an engine or a gateway and turns low-power drawing on at display scales of 1.25, 1.5 and 2.
The main page's scope, spectrum and spectrogram must be drawn in tiles (framework plan, Section 153): the margins'
canvases at the screen's density, the plot area's at one pixel per CSS pixel, the plot's own canvas not shown. The
scope's frame must be whole along its left edge, a pointer over the plot area must give the cursor's readout, and
turning low-power drawing off and on must take the tiles away and make them again. Every page must load with no
uncaught exception, the lock-in page's strip chart in tiles and its X-Y and polar plots whole. Magnified screenshots of
the scope's corner with and without tiles go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\sgram_gl_render_check.py
```

serves the main page without an engine or a gateway and draws its spectrogram by WebGL2 and by the 2D canvas
(interfaces note, Section 9.14; framework plan, Section 156.9) in a headless Edge, first with the graphics processor
allowed: Automatic must take WebGL; for rows whose levels depend on frequency only the plot area must look the same
both ways, pixel by pixel, and the whole plot must differ only along the frame; one row at the top of the colour scale
among floor rows, moved a row a draw, must show in every WebGL draw and in only some 2D ones; the text canvas must show
with "no data" only; the cursor's two lines must sit at the pointer and go with it; a change of the colour map must
take a quarter of the 2D time or less; and a lost context must go back to the 2D drawing. Then with the drawing on the
processor: Automatic must draw in 2D, and WebGL must draw with the software renderer the same picture as the 2D canvas.
Screenshots go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\volume_live_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\calibration_end_to_end_check.py --page
```

start the engine (shared input and output) and the gateway. The first reads each stream's Windows volume settings.
The second plays a 1 kHz tone at -20 dBFS for a few seconds, reads it back on input 1, sets the factors from
stand-in DMM readings, checks the spectrum's CSV in dBV, loads an equaliser for a 6 dB shelf and compares the engine's
filtered ring with SciPy on the raw ring (information only, as the gateway designs its own equaliser) and in
third-octave bands, and with `--page` renders the Calibration page in a headless Edge. It makes
a calibration in memory only and never saves one, and it does not change Windows' volume settings.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\persistence_render_check.py
```

starts the engine (shared input and output) and the gateway, plays a 1 kHz tone at -20 dBFS, sets the generator
trigger with a span of 2 ms and drives the scope's persistence in a headless Edge with a fresh profile: 32 traces once
per trace, per sample with the colour map, 0.5 s with the scope stopped so that the picture fades, and off. It checks
that the pictures have the plot's size and carry the page's settings, that 500 traces are counted a second (every
other trigger, since traces do not overlap), that the picture fades below one step two seconds after the scope
stopped, and that no JavaScript error occurs, and saves a screenshot after each step (`--out DIR`).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\xy_live_check.py
```

starts the engine (shared input and output) and the gateway, opens the main page in a headless Edge with a fresh
profile and its popup blocker off, sets a span of 10 ms and opens the X–Y window from the scope's X–Y button. Silent, it
checks that each trace holds every frame of the span, equal scales, and that the heading fits the window. Then it
plays a 1 kHz tone at -20 dBFS for at most 30 s (a timer stops it), turns the persistence on and checks the engine's
picture: its size and X range against the window's settings, its fade rate, the axes held (one settings number over
3 s), the frames counted per second against the input's rate (within 5 %, a straight line through the pictures'
arrivals), the newest trace's samples on lit pixels (at least 99 %), a zoom's new picture over the view, and Clear
fitting the axes afresh. Silent again: off at the gateway, the window kept across a reload of the main page, no
JavaScript error, and the window closing itself when the main page closes. Screenshots go to `--out DIR`;
`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` choose the builds.

```powershell
node frontend\checks\waterfall_page_check.js
```

runs the 3D waterfall window's `waterfall.js`, with `display.js`, `plot.js`, `units.js`, `colormaps.js` and the 3D
drawing's `wf3d.js`, `sgramgl.js`, `wf3dgl.js` and `wf3dview.js`, in Node
against stand-ins for the browser's document, its canvases and the main page, posts it the main page's messages, and
checks what it asks for, the slices it keeps (the answer to its request, one slice every so many rows, the breaks, rows
of other settings), the axes, each logarithmic or linear (linear levels by plan Eqs. 300 and 301, their units and
labels), the Ranges panel's x, y and z (the slices of plan Eq. 302, typed levels kept in Top's and Bottom's lists,
Auto), the geometry of plan Eqs. (295) and (296), and the drawing calls of design B: the picture copied one step toward
the front, the slice that comes to the back drawn behind what is there with `destination-over`, its stroke and then its
fill, and every slice drawn again after a change, after N slices and when the slices stop; and the background subtracted
on the main page (framework plan, Section 172.8): each slice's mark, the text with the slices it holds, the heading's
mark, the line under Clear, the picture's line and Bottom's entry. No browser is used.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\waterfall_render_check.py
```

serves the pages from `frontend/web`, without an engine or a gateway, and opens the 3D waterfall in a headless Edge:
made-up rows posted as the main page posts them; in the browser's own canvas, a slice added by the shift must give the
picture a full repaint gives, pixel for pixel as shown but for the edges' rounding; it prints the time a slice, a frame
and a full repaint take, draws both axes linear, and sets the three ranges. Then the main page's 3D button, clicked as a
person would, opens the window, and rows handed to the main page's spectrogram code reach it. Screenshots go to
`--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\wf_gl_render_check.py
```

serves the 3D waterfall window the same way and draws it by WebGL2 and by the 2D canvas (interfaces note, Section 35.4;
framework plan, Section 156.13) in a headless Edge, first with the graphics processor allowed: Automatic must take
WebGL; the oblique view must look the same both ways after a mean over 5 by 5 pixels, the labels left out (at most 200
pixels differing by more than 16 of 255), with its times as page text; the perspective view must draw the stack with its
labels inside the plot, the frequencies' and the times' off the slices from the start and from behind, the times' also
from the side (plan Section 156.14), the levels' from the start and the side (Section 156.15); with the gimbal button
off a drag and the wheel must leave the camera, and with it on they must turn it 0.4° a pixel across and 0.3° down and
move it 10 % a notch, a double click and Reset view bringing back its start; a lost context must draw in 2D again, the
perspective oblique and said so. Then with `--disable-gpu`: Automatic must draw in 2D, and WebGL chosen must draw with
the software renderer the graphics processor's pictures. Screenshots go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\capture_check.py
```

serves the pages without an engine or a gateway, with a stand-in for the data folder's upload, and checks the picture
of a plot (interfaces note, Section 9.15; framework plan, Section 170) in a headless Edge drawing on the processor: each
picture's plot must match a screenshot of the plot on the page (the main page's scope, its spectrogram in 2D, drawn by
WebGL with the software renderer, and split by low-power drawing at a density of 2), the cursor's readout must be in
the bar after a right-click in the plot area and not after one in a margin, also on the FRA page, the menu must save,
send to the upload and close, Shift with the right-click must leave it shut, and the lock-in page's own plots must give
pictures too. The text in each picture's PNG (framework plan, Section 170.9) must follow IHDR with every CRC as zlib
computes it, its Title, Creation Time, Description and, with a state given to the header, Source as the bar and the
state give them, read by the check and by Pillow, and its tIME the same moment in UTC, in the downloaded file too;
whether the clipboard's PNG keeps the text is printed as a note. Pictures and screenshots go to `--out DIR`.

```powershell
node frontend\checks\capture_png_text_check.js
```

runs `web/capture.js` in Node and checks the PNG's text writer (framework plan, Section 170.9): the CRC against the
check value of CRC-32/ISO-HDLC and against Node's `zlib.crc32`, the chunks written into a PNG (order, CRCs, the iTXt
layout, control characters, tIME's bytes), a PNG with its own tIME, bytes that are not a PNG, and the Creation Time
in RFC 3339 in five time zones.

```powershell
node frontend\checks\bgsub_check.js
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\bg_subtract_check.py
```

check the background subtracted from the spectrum and the spectrogram (interfaces note, Section 9.16; framework plan,
Section 172). The first runs `web/bgsub.js` in Node: the mean and the median of a background, the median's
correction, the subtraction on levels and on the rows' codes and its table against the exact result, the percentile,
and on simulated noise the median's store and the residue's scatter of Eq. (569). The second serves the pages without
an engine or a gateway and drives the main page in a headless Edge: the spectrogram in 2D and by WebGL and the
spectrum, each with a background measured from stand-in rows or frames, the switch, the levels drawn, Bottom's entry,
the dialog and the picture's line; and the rows handed to a stand-in 3D waterfall window, subtracted code for code as
the 2D spectrogram draws them while the switch is pressed, raw otherwise.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\si_prefix_render_check.py
```

checks the SI prefixes M, k, m, u and n typed or pasted into the frequency, level, resistance, capacitance and
inductance fields (interfaces note, Section 9.17; framework plan, Sections 174 and 174.7) in a headless Edge against a
stand-in gateway: on each of the 14 pages the fields that carry `data-si-prefix` must be those of the plan's Table 400,
the attribute's value the power of ten of the field's unit (-12 for pF, -9 for nH, empty otherwise); keys pressed as a
user presses them must turn 1.5 then k into 1500 with one input event and one change on Enter or Tab, give each
prefix's factor exactly (1.1 then m reads 0.0011), and change nothing for a held key, Ctrl+k, K, an empty field or an
unmarked field; the change sent on focusout for a browser that fires none must come once and only while the field
holds the number written; a paste of "1.5k" must read 1500 while "42" and "1.5kHz" stay the browser's; the
Generator's tone frequency 1.5 then k must send `freq_hz` 1500; and on the Impedance page 100 then n in a capacitance
in pF must read 100000, 10 then u in an inductance in nH 10000, and R's capacitance so converted must send `c_pf`
100000.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\spectrum_margin_render_check.py
```

serves the main page from `frontend/web` the same way, gives it a made-up state and spectrum (16384 points at 192 kHz,
HFT144D, two inputs), and checks the spectrum's right margin (interfaces note, Section 9.2) at 1600, 1440 and 1280 px:
the column right of the plot area and inside the canvas; each line no wider than the column; Save CSV where a click
lands on it; "points" over 16384 and "ENBW" over 53.19 Hz, the pairs 6 px apart; and the bin in the column's title.
It also checks the octave bands (1/3 and 1/24), the triggered spectrum, a minimized panel and a maximized one.
Screenshots go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\plot_readouts_render_check.py
```

serves the main page the same way with made-up traces on the scope, the spectrum and the spectrogram, moves the
pointer over each at 1600, 1440 and 1280 px, and checks each cursor readout (interfaces note, Section 9.2): in the
strip above the plot area from 12 px right of the y unit to the plot area's right edge, its text level with the
unit's, not cut, every canvas pixel under it the backdrop, no element of the page over it, in 11 px figures; and none
in a minimized panel. Screenshots of each plot's top go to `--out DIR`.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\fra_live_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\files_live_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\meters_live_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\histogram_live_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\generator_live_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\all_pages_render_check.py --out DIR
```

start the engine (shared input and output) and the gateway and check, through the gateway, the FRA (a stepped and a
swept sine through the speaker and the microphone, the impulse route, the gates, the CSV exports, and the sweep's
harmonics and their noise floors against the stepped sine's), the recorder and
the Files page (a recording, its downloads, zips and WAV, a snapshot and every trace's CSV, the data folder left as it
was), the meters against a tone, the histogram of the samples against a tone (its counting, its statistics against
the meters' and a sine's, Hold, Clear, the range, the refusals and the gateway's processor time), the Generator page's
rows, a source and a filter read back from the output ring, and
every page rendered in a headless Edge (framework_plan.md, Section 36.8). The tone checks take `--dbfs` for a quiet
room.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\preset_live_check.py
```

starts the engine (shared input and output) and the gateway and checks the presets (interfaces note, Section 36;
framework_plan.md, Section 86.17): a preset of the current settings saved, every tool changed by a preset and the
saved one loaded back, each compared with the current settings section by section; Section 86.9's example read in
the lock-in's eight demodulators, its tone on outputs 1 and 2 at `--dbfs` (−30 dBFS by default); a device not present,
a tone and a harmonic above half the rate skipped with their reasons; the input's name as a pattern; a snapshot's
preset; Delete; the report in the gateway's console; and the data folder left as it was.

`frontend/checks/loopback_page_check.py` checks an interface whose output 1 is cabled to inputs 1 and 2, at one
exclusive rate, through the pages in a headless browser (framework_plan.md, Section 65): it chooses the interface and
the rate in the main page's lists, plays tones and reads the gains and the measurements (also with the 7-term
Blackman-Harris window, where a digital loop must show at least 120 dB below the tone), measures the output-to-input
offset, runs a stepped FRA, and chooses the devices the engine started on again. It refuses to start while another
engine runs and plays sound on the interface's outputs:

```
python frontend/checks/loopback_page_check.py --device E2x2 --rate 192000 --out DIR
python frontend/checks/loopback_page_check.py --device E2x2 --rate 48000 --high-freq 15000 --high 20000 --out DIR
```

`frontend/checks/genmod_live_check.py` checks the generator's modulation through an interface's loops (interfaces note,
Section 42.5; framework_plan.md, Section 105): it starts the engine on the interface in exclusive mode and the gateway,
sets tones and their modulation over the REST route, and compares the engine's output ring with the closed form of each
modulation, a digital loop's input with the output, and the input's lines with the theory; through an analog loop it
compares each line over the carrier's. The E2x2 returns its USB outputs 3 to 6 to the inputs of the same numbers
digitally; on Windows its driver offers stereo devices only, so the check runs on Linux there. It refuses to start while
another engine runs and plays sound on the loops' outputs:

```
python frontend/checks/genmod_live_check.py
python frontend/checks/genmod_live_check.py --device E2x2 --rate 48000 --carrier-loop 3 --modulator-loop 4 --analog-loop 1 --save lines.json
```

`frontend/checks/loopback_slip_test.py` counts how often an interface's output-to-input alignment slips
(framework_plan.md, Section 70): it opens the streams again and again in exclusive mode, plays a tone on the outputs
given while recording the inputs given, finds in each opening the lasting phase steps of whole frames, the runs of exact
zeros and the dips, and appends each opening to a results file under a condition label; `--summary` compares the
labels (share of openings that slipped with its 95 % interval, slip times and sizes, Fisher's exact test between each
pair). It plays sound on the outputs given and refuses to start while another engine runs:

```
python frontend/checks/loopback_slip_test.py --device E2x2 --rate 192000 --openings 30 --label "supply A"
python frontend/checks/loopback_slip_test.py --summary slip_results.jsonl
```

On Windows the E2x2's driver offers stereo devices only, so the test there names the two devices and records the
analog loop (framework_plan.md, Section 70.5). The driver accepts exclusive mode only at the rate set in its control
panel, so `--rate` must equal that rate; `--shared` opens the devices in shared mode at whatever rate that is:

```
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --rate 192000 --outputs 1 --inputs 1,2 --openings 30 --label "windows exclusive"
python frontend/checks/loopback_slip_test.py --capture-device "Analog 1/2" --render-device "Playback 1/2" --shared --outputs 1 --inputs 1,2 --openings 30 --label windows
```

`frontend/checks/e2x2_gain_stability.py` records the gain and phase of such a loop with the lock-in for an hour
(framework_plan.md, Section 53), with the columns `scripts_archive/lockin_gain_stability.py` reads.

```powershell
& "C:\ProgramData\anaconda3\python.exe" gateway\tools\live_suite.py --dbfs -16 --log live.txt
```

runs every live check through the gateway one after the other, each with its own engine, and prints a line per check
with the failed lines; `--only NAME ...` runs some of them. Like the checks it runs, it needs the pass-through from the
output to the input described at the start of this section.

## Profiling

`frontend/tools/perf_profile.py` measures what the pages cost, in a headless browser (Edge on Windows, Chrome or
Chromium elsewhere) driven over the DevTools protocol. For each page, over a window after a warm-up, it counts the
WebSocket messages the page receives per kind (the text messages by their `type`, the binary ones by the kind in their
header) with their rate, bytes per second and arrival intervals; the animation frames in which a canvas was drawn,
against all animation frames (the refresh rate one sees); canvas calls, DOM mutations and long tasks; the renderer's
main-thread time in script, layout and style, and its JS heap; the CPU and memory of the browser's processes and of the
engine and the gateway. It also times the HTTP round trip to the gateway, and measures once with every page open at
once. Nothing is played. The results go to a JSON file and a table.

With the engine and the gateway started by the profiler on this computer:

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\perf_profile.py --local --json perf-local.json
```

With the engine and the gateway running on another computer, reached over a cable or Wi-Fi: start them there (the
gateway listens on every network interface by default; `--host` sets the address on the network you trust), then point
the profiler at it.
`--remote-cmd` is a command that runs Python on that computer with a script on its standard input; the profiler sends it
`frontend/tools/perf_sampler.py` for each window, which reports the engine's and the gateway's CPU and memory there (it
needs psutil). The gateway asks for no password: on a network you do not trust, start it with `--local-only` and reach
it through an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 USER@HOST`, then `--url http://127.0.0.1:8765`).

```bash
~/soundcard-engine-build/linux-release/engine --capture-shared --no-render &
~/soundcard-gateway-build/linux-release/gateway --port 8765 &
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\perf_profile.py --url http://ADDRESS:8765 --remote-cmd "ssh USER@ADDRESS python3 -" --json perf-remote.json
```

`--pages main lockin` limits the pages (by name: main, generator, lockin, fra, sweeps, impedance, meters, files,
filters, calibration), `--seconds` sets the window (15 s; a longer one shows the rare stalls of a wireless link),
`--fps` the gateway's frame rate with `--local`, `--with-output` opens the output stream with `--local`, `--set
main:persist=records:32` sets a control of a page by its id before the measurement, as a user's choice (the scope's
persistence here; repeat it for more controls), and `--gpu` lets the browser draw on the GPU; without it the canvases
are drawn on the CPU, as in the checks, which costs more than in a desktop browser. `python
frontend/tools/perf_sampler.py 15` on the gateway's computer prints the engine's and the gateway's CPU and memory over
15 s by itself.

`frontend/tools/persist_measure.py` measures the scope's persistence (interfaces.md, Section 24) on this computer: it
starts the engine (both streams in shared mode), the gateway and a headless Edge, plays a 1 kHz tone at -20 dBFS through
the default output, sets the generator trigger, and for each of four settings compares the traces the engine counts per
second of capture with what the trigger allows, and reads the skipped and dropped counts, the pictures published and
received and their size on the connection:

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\persist_measure.py --page-timing --hidden --json persist.json
```

`--page-timing` also times the page's drawing of the scope and of the picture, `--hidden` then measures what a page
that reports itself hidden still receives and the time to its first picture when it shows again, and
`--save-pictures DIR` keeps a few pictures of each setting for measuring how they compress. Set `SCM_GATEWAY_BIN` to
measure another gateway build.

`frontend/tools/perf_matrix.py` runs `perf_profile.py` on the main page over a matrix of the gateway's passes per second
(`--fps` 30, 60 and 120) and persistence pictures per second (`--persist-rate` 10 to 100), with the persistence off, at
32 traces and at infinite length, and prints a table of what the page receives and draws and what each part costs
(`--out DIR` keeps each profile and a summary). With `--local` each case starts its own engine and gateway; against a
gateway elsewhere, `--restart-cmd` starts that gateway again with each case's rates, `{fps}` and `{rate}` filled in
(the script's help shows an example):

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\tools\perf_matrix.py --local --out perf-matrix
```

`--trace` records the browser's own trace over each window and lists each thread's busy time and the events with
the most time of their own: where the time outside the page's scripts goes, such as the compositor drawing the
page in software (`SoftwareRenderer::DoDrawQuad`) or the renderer handing it the changed canvases (`Commit`).
Tracing costs time itself, so the other numbers are taken from a run without it. `--no-frames` leaves out the profiler's own
animation-frame loop, which counts the frames drawn but keeps the browser producing a frame for every display
frame: on the Linux mini PC it added about 2 points to the main page's main thread and 9 to the browser's
processes. The header's Display
settings (display.js) are set like any control: `--set main:hdr-redraw=15` caps the plots' redraws at 15 a second
and `--set main:hdr-lowpower=true` draws at one pixel per point, for the pages measured after it; `--scale 2`
measures a display of density 2.

`--cpu-profile` samples each page's JavaScript over its window with the browser's own profiler and lists the functions
and the scripts with the most time of their own, in milliseconds per second (10 ms/s is 1 % of a core); `(program)` is
the browser's work outside the page's scripts, which includes drawing the canvases on the CPU, and `(garbage collector)`
the freeing of memory.

The program is meant to run on small and old computers as well (a Raspberry Pi, a recycled mini PC). Three options of
`perf_profile.py` stand in for a slower computer, each with its limits:

- `--cpu-throttle 4` slows the page's main thread four times (the DevTools protocol's CPU throttling): its scripts,
  style, layout and the canvases drawn there, but not the browser's other threads, the GPU, the engine or the gateway.
  It works on any computer and needs nothing installed.
- `--cpus 0,1` (Linux) runs the engine, the gateway and the browser on those processors only (`taskset`), as on a
  computer with fewer cores.
- `--clock 1200` (Linux) caps every processor's clock at 1200 MHz for the run, which slows every part as a slower
  processor would; the memory, the GPU and the network keep their speed. `perf_matrix.py --clocks 4000 2000 1200 800`
  repeats its cases at each clock. A clock does not stand for a given board: how fast a board is takes a measurement on
  the board itself.

The clock cap needs root. The helper `frontend/tools/scm-cpu-cap.sh` writes only the processors' highest clock
(`scaling_max_freq`), from 400 to 4000 MHz, or full speed again with `max`; it is installed once by an administrator,
with a sudoers rule that lets the measuring user run that program, and only it, without a password:

```bash
sudo install -o root -g root -m 755 frontend/tools/scm-cpu-cap.sh /usr/local/sbin/scm-cpu-cap
echo "$USER ALL=(root) NOPASSWD: /usr/local/sbin/scm-cpu-cap" | sudo tee /etc/sudoers.d/scm-cpu-cap > /dev/null
sudo chmod 440 /etc/sudoers.d/scm-cpu-cap && sudo visudo -c
```

A cap holds until the next call or a reboot, and slows everything else on the computer meanwhile. `perf_profile.py`
sets full speed again when its run ends, whatever ends it; by hand it is `sudo /usr/local/sbin/scm-cpu-cap max`
(`--clock-cmd` gives another command, with `{mhz}` where the clock goes). To remove the helper:

```bash
sudo rm /etc/sudoers.d/scm-cpu-cap /usr/local/sbin/scm-cpu-cap
```

For the time of the engine and the gateway by function, Linux's `perf` samples a running process (`perf record -g -p
PID -- sleep 15`, then `perf report`). Ubuntu lets an ordinary user profile only after `sudo sysctl -w
kernel.perf_event_paranoid=1`, which holds until the next reboot; `sudo sysctl -w kernel.perf_event_paranoid=4` brings
back Ubuntu's default.
The browser's own program carries no function names, so for the pages the CPU profile above says more.
