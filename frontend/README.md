# First front end: scope, spectrum, spectrogram and tone generator

A web page that shows the engine's input as a triggered scope, an averaged spectrum and a spectrogram, and sets a sine
on the output,
served by a Python gateway that reads the engine's shared memory. The interfaces between the engine, the gateway and
the page are specified in `notes/framework/interfaces.md`; the design is in `notes/framework/framework_plan.md`
(Sections 7, 10 and 14).

## What runs where

| Part | File | Role |
|---|---|---|
| Engine | `engine/apps/engine_main.cpp`, built as `engine.exe` | Opens one input and one output stream, writes the input into its stream mapping, plays the generator, and takes commands from the command ring in shared memory |
| Helper library | `engine/src/shm_access.cpp`, built as `shm_access.dll` | Atomic loads, stores, fetch-and-add and compare-and-swap for the counters in shared memory; whether a client could do without it is examined in `notes/framework/interfaces.md`, Section 7.1 |
| Client package | `frontend/scm_client/` | `layout` (the shared structures as NumPy types), `atomics`, `shm`, `engine` (finding the engine, state, events, client registration, commands), `reader` (the reader of the stream mapping, Eq. 7 of the plan), `processing` (scope, spectrum and spectrogram rows), `accent` (the Windows accent colour) |
| Gateway | `frontend/gateway.py` | Serves the page, sends it the traces over a WebSocket, and turns its tone settings into commands |
| Page | `frontend/web/` | `index.html`, `style.css` (every colour with its source), `colormaps.js` (the spectrogram's colour maps), `app.js` (drawing and controls) |
| Tools | `frontend/tools/` | `make_colormaps.py`, which writes `colormaps.js` from matplotlib's colour-map tables |
| Checks | `frontend/checks/` | `layout_check.py`, `processing_checks.py`, `page_logic_check.js`, `page_render_check.py`, `end_to_end_check.py` |

## Running it

The engine's targets `engine`, `shm_access` and `layout_dump` are built with the engine's presets (see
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

## The page

- **Display**: which of the three plots are shown (a hidden plot is not sent by the gateway), the frequency axis of
  the spectrum and the spectrogram (logarithmic or linear), and Hold, which stops all traces.
- **Window controls**: each plot panel has the Windows caption buttons. Minimize folds the panel to its title and
  keeps it receiving data, so the spectrogram's history goes on growing; Maximize gives the panel the whole plot area
  while the others keep running unseen; Close stops the gateway sending that plot (the Show boxes reopen it).
  Only the spectrogram keeps data in the page that a close would lose, so closing it asks first.
- **Scope**: time span from 1 ms to 1 s, vertical range, trigger mode (auto, normal, free running), slope (rising or
  falling), trigger level and channel, trigger position (0 to 100 % of the span before the trigger) and holdoff. The
  trigger crossing is located between samples, so the trace does not jitter by a sample. Holdoff works as on an
  oscilloscope: after an accepted trigger, crossings within the holdoff are ignored, which steadies the trace on bursts
  and complex waveforms. Run, Stop (the trace stays) and Single (the first trigger after pressing it, then stop; in
  free-running mode the first full span). Spans longer than two samples per pixel are drawn as minimum-maximum pairs
  per pixel. The trigger runs in the gateway, so its settings are shared by every page of one gateway.
- **Spectrum**: FFT length from 1024 to 262144, window (flat top, Blackman-Harris, Hann, rectangular), bottom of
  the dB scale. The scale is dB relative to full scale with a full-scale sine at 0 dBFS. Averaging, with the rules of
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
- **Tone generator**: frequency, level in dBFS (peak), output channels, Start and Stop. A change of frequency while the
  tone plays is phase-continuous; a change of level or channels cross-fades. The engine holds the level at its limit
  (−6 dBFS by default) and reports the level it applied. Stopping the gateway with Ctrl+C switches the tone off; if the
  gateway ends without doing so, the engine switches the tone off at its next check of the clients (once a second),
  and if the gateway hangs, after three seconds without its heartbeat.
- **Engine and events**: the devices and formats, the counters of the input stream (gaps, discontinuities, repeated
  packets and the others), and the newest engine events.

## Checks

```powershell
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
spectrogram rows (their number and interval, levels, averaging of fast segments, flags at a break), and the reader
(data across the end of the ring, missed frames when the reader falls behind, pieces around gaps and
discontinuities), on synthetic data.

```powershell
node frontend\checks\page_logic_check.js
```

runs `colormaps.js` and `app.js` in Node against a stand-in for the browser's document, canvas and WebSocket, feeds
them the gateway's messages, and checks that the spectrogram paints the colours of its colour map, repaints on a change
of orientation or colour map, and that the scope's actions and the views reach the gateway. No browser is used.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\page_render_check.py
```

starts the engine and the gateway, opens the page in a headless Microsoft Edge with a fresh temporary profile, and
drives it over the DevTools protocol: a tone from the speakers, the cross-spectrum, both spectrogram orientations, a
linear average of 20 FFT frames, and the window controls (a minimized spectrogram keeps storing rows, a maximized
panel hides the others, a closed scope gets no frames until it is reopened). It fails on any JavaScript error and
saves a screenshot after each step; `--silent` plays nothing.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\end_to_end_check.py --silent
```

starts the engine (input only, shared mode) and the gateway, connects as the page does, and checks the scope,
spectrum and spectrogram messages, the rate of spectrogram rows, that a hidden view is not sent, and the scope's run
states. Nothing is played. Without `--silent` the engine also opens the output and the check plays a tone at
−36 dBFS from the speakers to the microphone for about four seconds: the level at its frequency with the tone on and
off, and after a change of frequency. With `--exclusive-input` the input is opened in exclusive mode, which
bypasses the processing Windows may apply to a shared input; the output stays shared. Either way it stops the
engine with the `shutdown` command at the end.
