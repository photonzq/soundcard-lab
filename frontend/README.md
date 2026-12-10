# First front end: scope, spectrum, spectrogram, measurements and signal generator

A web page that shows the engine's input as a triggered scope, an averaged spectrum and a spectrogram with basic
measurements of both, and sets a tone and the generator's other signals on the output, served by a Python gateway. The
engine computes the scope and the spectrum itself and publishes them in shared memory; the gateway sets them with
commands, forwards them, and computes the spectrogram and the measurements. A second page, the generator page, shows
the generator as a block diagram, with the routing of the tone and the sources to the outputs, beside a preview of
what the engine gives the output device in time and in frequency. The interfaces between the engine, the gateway and
the pages are specified in `notes/framework/interfaces.md`; the design is in `notes/framework/framework_plan.md`
(Sections 7, 10 and 14).

## What runs where

| Part | File | Role |
|---|---|---|
| Engine | `engine/apps/engine_main.cpp`, built as `engine.exe` | Opens one input and one output stream, writes the input into its stream mapping, runs the live oscilloscope and spectrum and publishes them in the results mapping, plays the generator's tones and sources, and takes commands from the command ring in shared memory |
| Helper library | `engine/src/shm_access.cpp`, built as `shm_access.dll` | Atomic loads, stores, fetch-and-add and compare-and-swap for the counters in shared memory; whether a client could do without it is examined in `notes/framework/interfaces.md`, Section 7.1 |
| Client package | `frontend/scm_client/` | `layout` (the shared structures as NumPy types), `atomics`, `shm`, `engine` (finding the engine, state, events, client registration, commands), `reader` (the reader of the stream mapping, Eq. 7 of the plan, and a copy of a range of frames), `results` (the reader of the engine's results mapping), `sweeper` (the sweeps of level and frequency of the Sweeps page, interfaces.md Section 26.3), `input_filter` (the input filter's designs with SciPy, its limits, presets and the response, impulse and step the Filters page plots), `genfilter` (the filter on each generator source: its blocks, their design as sections and a linear-phase FIR, its limits and the response the editor plots), `processing` (the reference scope, spectrum and spectrogram rows), `measure` (the measurements), `monitor` (the generator page's preview of the output ring), `accent` (the Windows accent colour), `calibration` (the conversions, the CSV readers and the IIR equaliser), `calibrationweb` (the gateway's calibration: files, procedures, the equalisers, the lock-in's factors), `calexport` (physical units in the exports) |
| Gateway | `frontend/gateway.py` | Serves the page, sets the engine's scope and spectrum with commands and sends the page their results over a WebSocket, computes the spectrogram rows and the measurements, and turns the tone and source settings into commands; with an engine that publishes no results it computes the scope and the spectrum with the reference code |
| Pages | `frontend/web/` | `index.html`, `style.css` (every colour with its source), `colormaps.js` (the spectrogram's colour maps), `app.js` (drawing and controls), `plot.js` (the plot area and axes both pages use), the generator page `generator.html` with `generator.js`, the Meters page `meters.html` with `meters.js`, the Sweeps page `sweeps.html` with `sweeps.js` (interfaces.md, Section 26.4), the Filters page `filters.html` with `filters.js` (the input filter, `notes/framework/interfaces.md`, Section 20), `genfilter.js` (the filter editor of a generator slot, shared by the generator page and the FRA page, Section 25), the Calibration page `calibration.html` with `calibration.js`, and `units.js` (every page's choice of units, Section 22.6) |
| Tools | `frontend/tools/` | `make_colormaps.py`, which writes `colormaps.js` from matplotlib's colour-map tables; `make_impedance_equations.js`, which writes `impedance_equations.js`, the impedance page's equations as MathML, with KaTeX (`node frontend\tools\make_impedance_equations.js <path to katex.min.js>`) |
| Checks | `frontend/checks/` | `layout_check.py`, `processing_checks.py`, `page_logic_check.js`, `page_render_check.py`, `engine_results_check.py`, `end_to_end_check.py`, `input_processing_check.py`, `generator_page_check.js`, `generator_render_check.py`, `gateway_send_check.py`, `recordings_check.py`, `record_page_check.js`, `files_check.py`, `header_check.js`, `pages_header_check.py`, `sweeper_check.py`, `sweep_standin.py`, `sweeps_page_check.js`, `meters_harmonics_check.py`, `fra_outputs_check.py`, `fra_parallel_check.py`, `phase_coherence_check.py`, `meters_page_check.js`, `meters_page_render_check.py`, `fra_math_check.js`, `lockin_history_check.js`, `feedback_end_to_end_check.py`, `counters_reset_check.py`, `gateway_actions_check.py`, `impedance_check.py`, `impedance_service_check.py`, `impedance_page_render_check.py`, `input_filter_design_check.py`, `input_filter_end_to_end_check.py`, `calibration_check.py`, `calibration_gateway_check.py`, `calibration_export_check.py`, `calibration_page_check.js`, `lockin_units_check.js`, `volume_live_check.py`, `calibration_end_to_end_check.py`, `persistence_render_check.py`, `passthrough_gateway_check.py`, `passthrough_render_check.py`, `passthrough_live_check.py`, `genfilter_check.py`, `genfilter_page_check.js`, `genfilter_live_check.py` |

## Running it

The engine's targets `engine` and `shm_access` are built with the engine's presets (see
`engine/README.md`), for example from a "Developer PowerShell for VS" window in the `engine` folder:

```powershell
cmake --preset msvc-release
```

```powershell
cmake --build --preset msvc-release
```

Then start the engine, in its own window. By default it opens the default input and output in exclusive mode,
timer-driven; `--capture-shared` and `--render-shared` share the devices with other programs instead, and `--help`
lists the other options (devices, buffer, level limit, ramp time).

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-release\engine.exe"
```

Start the gateway in a second window, from the repository folder; it needs NumPy and aiohttp, and finds the engine by
itself (it keeps looking if the engine is started later or restarted):

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\gateway.py
```

Open `http://127.0.0.1:8765/` in a browser. The gateway listens on 127.0.0.1 only; `--port` changes the port. The
client package looks for `shm_access.dll` in the folder named by the environment variable `SCM_ENGINE_BIN`, and
otherwise in the build folders of the presets `msvc-release`, `msvc-debug` and `msvc-asan`.

## Frequency response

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

- **Every page** has the same header: links to the pages with the current one marked, Stop output at the right,
  an "Output: …" indicator while something plays, and "Input clipping" or "Output clipping" for 5 s after an
  overload. Folded panels, minimized plots and similar choices are kept across reloads
  (`notes/framework/interfaces.md`, Section 8.3).
- **Cursor readouts**: the pointer over the scope, the spectrum or the spectrogram shows the coordinates and each
  trace's value beside the plot's title.
- **Input** and **Output**, first in the sidebar: a device dropdown each, from the engine's list of endpoints, and a
  mode (input: shared and raw, shared with Windows' processing, or exclusive; output: shared or exclusive), so the
  engine reopens its input or output on another device or in another mode while it runs. Changing the output stops
  the tone and the sources, so the page asks first when one plays. When Windows applies an effect such as noise
  suppression to a shared input, the Input panel opens with a warning and the ways out (the raw input, exclusive
  mode, Windows' sound settings, and, on a device without a raw input, switching the enhancements off with your
  consent, put back when the engine closes); otherwise each panel is folded to its device and mode
  (`notes/framework/interfaces.md`, Sections 17.3 and 17.6).
- **Display**: which of the three plots are shown (a hidden plot is not sent by the gateway), the frequency axis of
  the spectrum and the spectrogram (logarithmic or linear), and Hold, which stops all traces.
- **Window controls**: each plot panel has the Windows caption buttons. Minimize folds the panel to its title and
  keeps it receiving data, so the spectrogram's history goes on growing; Maximize gives the panel the whole plot area
  while the others keep running unseen; Close stops the gateway sending that plot (the Show boxes reopen it).
  Only the spectrogram keeps data in the page that a close would lose, so closing it asks first.
- **Scope**: computed by the engine. Time span from 1 ms to 1 s, vertical range, trigger mode (auto, normal, free
  running), trigger position (0 to 100 % of the span before the trigger) and holdoff, and the engine's four trigger
  types, each with its own fields: an edge (channel, rising, falling or either slope, level, hysteresis), a window (the
  signal leaves or enters the band between two levels), a pulse width (a pulse above or below the level that is
  shorter, longer, inside or outside two widths), and the generator's tone (a trigger phase, and the output-to-input
  offset in frames), which keeps a response standing still however noisy it is. In free-running mode the trigger's
  fields are hidden. The trigger crossing is located between frames, so the trace does not jitter by a frame. One
  button stops and runs the scope, and Single takes the first trigger after it is pressed (in free-running mode the
  first trace) and stops. Spans longer than two frames per pixel come as minimum-maximum pairs per pixel. The settings
  are shared by every page of one gateway. **Persistence** draws, instead of the newest trace, a picture of every trace
  the engine takes, as a digital-phosphor oscilloscope does: each pixel as bright as the traces pass through it often,
  so that a rare glitch or a jittering edge stays visible. Its length is 8, 32 or 128 traces, 0.5, 2 or 10 s, or
  infinite; it counts each pixel once per trace or the time the waveform spends there (per sample); it is coloured in
  the channel's colour or with the spectrogram's colour map; Clear persistence starts it again, as does any change of
  the scope's settings, of the vertical range or of the plot's size (`notes/framework/interfaces.md`, Section 24).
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
  newest row at the right, frequency up), history (5 to 60 s), colour map (viridis, magma, inferno, cividis) and the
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
  (−6 dBFS by default) and reports the level it applied. Stopping the gateway with Ctrl+C switches the tone off; if the
  gateway ends without doing so, the engine switches the tone off at its next check of the clients (once a second),
  and if the gateway hangs, after three seconds without its heartbeat.
- **Save CSV and Snapshot**: each plot's Save CSV link downloads its current result with its settings (the scope as
  the input's samples of the trace shown, at full rate); Snapshot, in the Display panel, keeps every result with all
  settings, listed on the Files page.
- **Engine and events**: the devices and formats, the counters of the input stream (gaps, discontinuities, repeated
  packets and the others), and the newest engine events.

## The Files page

`http://127.0.0.1:8765/files`, linked from every page's header, holds what is kept on disk, after Zurich
Instruments' LabOne (its plots' Save CSV, its history lists and its File Manager; `notes/framework/interfaces.md`,
Section 8.2).

- **Record**: starts the recorder (`frontend/recorder/record.py`, a process of its own that outlives the gateway) for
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
  rising edge on an output, or free running), the vertical range, the FFT length, the window, the averaging and the
  axes; a table gives per output the rms, peak, crest factor, DC, frequency and the strongest tone.
- **Filters** (`notes/framework/interfaces.md`, Section 25): each row's filter box, between its block and the buses,
  reads "No filter" or the active blocks in short with their sections, taps and delay, and "(not loaded)" when the
  engine does not have the filter. A click on it opens the filter editor (`genfilter.js`) beside it, a dialog of its
  own that is not modal: the blocks in order (high-pass and low-pass of the input filter's families, peaking, notch, low and high shelf, a graphic
  equaliser of octave or third-octave bands, a linear-phase FIR from a wanted response), each with its fields, Bypass,
  Up, Down and Remove; the magnitude, phase (less the FIR's constant delay) and group delay of the blocks being edited;
  and Apply, Revert, Off and Close (or Escape). The gateway designs the filter at the output's rate
  (`scm_client/genfilter.py`) and loads it into the engine (codes 93 to 95: the sections, the taps eight at a time,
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
- **Toolbar**: Add meter (channel and reading), the update interval (50 ms to 1 s), Reset Leq and holds, Default
  panels (RMS, LAF, peak to peak and peak frequency of channel 1), Snapshot (every result, listed on the Files page),
  Save CSV (the meters' newest interval, a column per input channel), and a line with the channels, the interval and
  the time Leq has integrated.
- **Trend plot** (bottom, folding): chosen readings against time. Add a trace with its own controls or a panel's
  Add to trend button, remove it with the cross by its name; up to six traces on at most two axes (one per unit),
  over the last 30 s to 1 h. The browser keeps an hour of values per trace; Clear empties them and Save CSV
  downloads them.

The levels are in dB relative to full scale until the toolbar's Units choice asks for physical ones (the Calibration page below). The A and C filters follow the analytic
curves within 0.7 dB up to 12.5 kHz at 48 kHz and within 0.16 dB at 96 kHz; at 48 kHz they read 3 dB low at 16 kHz.

## The Calibration page

`http://127.0.0.1:8765/calibration`, the ninth link in every header, makes the calibration in physical units (`notes/framework/interfaces.md`, Section 22; plan, Section 29). A calibration holds for one state of the interface, one setting of its gains, knobs and modes; the program does not read the interface's controls. Each panel's information icon explains its steps.

- **Outputs**: per output a tone at the calibration frequency and a chosen level, the DMM's reading at the connector, and Set K, which gives K_out = √2 V/a in V/FS.
- **Inputs**: per input Read (the tone's level from a block of the raw input, in the third of an octave round the calibration frequency), the DMM's reading across the input and Set K (K_in = V/x_rms); for a microphone, a calibrator's level with its reading, or the microphone's sensitivity, giving the level in dB SPL of a full-scale sine.
- **Response curves**: per input the latest single-channel FRA result through a loopback cable, a CSV file or a microphone's correction file (REW's format); outside the curve's range the correction tapers to 0 dB or holds the edge value; an optional boost limit; a plot of the target and the equaliser's response.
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
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\genfilter_check.py
node frontend\checks\genfilter_page_check.js
```

check the filter on each generator source without the engine and without sound. The first checks the designs against
SciPy (the cookbook sections against the bilinear transform of their analog prototypes, the high-pass and low-pass
against the input filter's, the graphic equaliser's base-10 centres and Q, the FIR from a response against `firwin2`
with its symmetry, delay and magnitude, a whole design against `sosfreqz`, the plots), the limits and refusals, and
the gateway's messages through a stand-in for the engine (codes 93 to 96 with their arguments, the state field
`generator.filters`, previews to one page, refusals keeping the previous filter, the load again after a new output
stream or rate, a gateway without an engine), and the rows (add, remove with codes 21, 41 and 96, convert both ways
with the settings and the filter, refusals, the state's rows). The second runs `genfilter.js` in Node and checks the
editor: its dialog and information icons, opened without being modal and shut by Close and Escape, blocks of every
kind added, edited, bypassed, moved and removed, the preview, apply and off messages with the slot's name, a view
drawn, the filter boxes' text, Revert, the FRA's slot held during a run, and the pages' markup (no filter lines in
the dialogs or on the FRA page).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\generator_render_check.py
```

renders the generator page in a headless Microsoft Edge with a fresh temporary profile against a stand-in gateway that
sends synthetic messages (no engine, nothing played), checks that every routing box sits on its crossing and that no
block's text overflows, opens a dialog, and saves screenshots.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\gateway_send_check.py
```

checks the gateway's sending with stand-in pages: a page that stops reading holds up neither the broadcasts nor the
other pages, misses only its own messages, and is given up after the send timeout.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\files_check.py
```

checks the Files page's gateway side without the engine: the CSV of each result against synthetic signals, snapshots
in CSV and HDF5 read back, the history's Save and Discard, the folder's listing, the zips of a recording and of a
snapshot read back, the WAV export on download, names that would leave the data folder, and Delete.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\recordings_check.py
```

checks the gateway's side of the recorder without the engine: the running list from stand-in status files (and one
left by a process that ended), Stop through the named event, Forget, the finished list and its export to WAV, the names
the page may send, and starting stand-in recorder scripts, one that registers and one that fails with its reason.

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
python frontend\checks\counters_reset_check.py
```

starts the engine and the gateway (the output renders silence, nothing is played) and checks the Reset counters
command: after a reset of the input's counters its packet count falls back to what arrived since while the output's
keeps rising, the same for the output, both at once, and the gateway's reply in the state.

```powershell
python frontend\checks\gateway_actions_check.py
```

runs the gateway's source handling against a stand-in engine that records the commands: bursts sent again after every
source set and kept for a stopped source's start, burst values stored only when valid and accepted, and refusals said.

```powershell
node frontend\checks\meters_page_check.js
```

runs `plot.js` and `meters.js` in Node against a stand-in document and checks the default panels, the messages the
page sends, each reading and unit against the meters and readout messages it is fed, adding, setting, closing and
moving panels, the history line, the trend plot (traces, axes, limits, CSV and the hour it keeps), the layout
restored after a reload, and the Harmonics setting and table.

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
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\sweeper_check.py
```

runs the gateway's sweeps through `sweep_standin.py`, a stand-in for the engine (tone 0, the sources, code 97 and
the harmonics slot) and its input, whose device is $y = 0.5x - 0.2x^3$ with noise of $3 \times 10^{-6}$ FS: a sweep
of level against the received level of Eq. (100), the compression point of Eq. (101) and the dynamic range of
Eq. (104) (framework plan), a sweep of frequency through a low-pass, a grid in both orders, the twin tones' $d_3$
against Eq. (102), each stop rule at its step, the output limits, Cancel and Stop output, the settings put back,
the filtered input, the messages and the refusals.

```powershell
node frontend\checks\sweeps_page_check.js
```

runs the Sweeps page in Node against a stand-in document: the messages it sends, the curves, axes, readings, units,
the CSV, the header's link and the Plots dialog.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\meters_harmonics_check.py
```

decodes the meters' harmonic columns and checks the gateway's code 82, on while a page shows the meters with
Harmonics ticked and off when none does, through the same stand-in engine, and the rows of the meters' CSV.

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
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\impedance_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\impedance_service_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\impedance_page_render_check.py
```

check the impedance page without the engine and without sound. The first recovers simulated devices through the
corrections of both modes, for every combination of skipped steps, and checks the interpolation, the representations,
the swap check, the flags and the files. The second runs the gateway's side with a stand-in for the engine's commands:
the sweeps of each step, a swapped step refused, calibration sets saved, loaded and imported, the files and the spot
mode. The third renders the page in a headless Edge with a fresh profile against a simulated fixture, operates its
controls and saves screenshots (`--out DIR`).

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\calibration_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\calibration_gateway_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\calibration_export_check.py
node frontend\checks\calibration_page_check.js
node frontend\checks\lockin_units_check.js
```

check the calibration without the engine and without sound: the conversions, the CSV readers and the equaliser
(within the tolerance at 48 and 192 kHz, the boost limit and the range rules kept, 0 dB at the calibration frequency,
every pole inside the unit circle); the gateway's procedures through stand-ins for the engine and the input, the
equaliser loaded with the input filter, the FRA and lock-in corrections, the volume warning and the files; the
physical units added to the exports; the Calibration page's panels and messages; and the lock-in page's conversions.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\volume_live_check.py
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\calibration_end_to_end_check.py --page
```

start the engine (shared input and output) and the gateway. The first reads each stream's Windows volume settings.
The second plays a 1 kHz tone at -20 dBFS for a few seconds, reads it back on input 1, sets the factors from
stand-in DMM readings, checks the spectrum's CSV in dBV, loads an equaliser for a 6 dB shelf and compares the engine's
filtered ring with SciPy on the raw ring, and with `--page` renders the Calibration page in a headless Edge. It makes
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
