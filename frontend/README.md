# First front end: scope, spectrum and tone generator

A web page that shows the engine's input as a triggered scope and an averaged spectrum and sets a sine on the output,
served by a Python gateway that reads the engine's shared memory. The interfaces between the engine, the gateway and
the page are specified in `notes/framework/interfaces.md`; the design is in `notes/framework/framework_plan.md`
(Sections 7, 10 and 14).

## What runs where

| Part | File | Role |
|---|---|---|
| Engine | `engine/apps/engine_main.cpp`, built as `engine.exe` | Opens one input and one output stream, writes the input into its stream mapping, plays the generator, and takes commands from the command ring in shared memory |
| Helper library | `engine/src/shm_access.cpp`, built as `shm_access.dll` | Atomic loads, stores, fetch-and-add and compare-and-swap, which Python needs for the counters in shared memory |
| Client package | `frontend/scm_client/` | `layout` (the shared structures as NumPy types), `atomics`, `shm`, `engine` (finding the engine, state, events, client registration, commands), `reader` (the reader of the stream mapping, Eq. 7 of the plan), `processing` (scope and spectrum), `accent` (the Windows accent colour) |
| Gateway | `frontend/gateway.py` | Serves the page, sends it the traces over a WebSocket, and turns its tone settings into commands |
| Page | `frontend/web/` | `index.html`, `style.css` (every colour with its source), `app.js` (drawing and controls) |
| Checks | `frontend/checks/` | `layout_check.py`, `processing_checks.py`, `end_to_end_check.py` |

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

- **Scope**: time span from 1 ms to 1 s, vertical range, trigger mode (auto, normal, free running), trigger level and
  channel. The trigger is a rising crossing of the level, placed at one tenth of the span and located between samples;
  spans longer than two samples per pixel are drawn as minimum-maximum pairs per pixel.
- **Spectrum**: FFT length from 1024 to 262144, window (flat top, Blackman-Harris, Hann, rectangular), number of
  segments averaged, logarithmic or linear frequency axis, bottom of the dB scale. The scale is dB relative to full
  scale with a full-scale sine at 0 dBFS. Below the settings the largest tone of each channel is shown with its
  frequency and level; the level is taken from the power in the window's main lobe, so it does not depend on where
  the tone falls between bins.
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
a break), the scope trigger, and the reader (data across the end of the ring, missed frames when the reader falls
behind, pieces around gaps and discontinuities), on synthetic data.

```powershell
& "C:\ProgramData\anaconda3\python.exe" frontend\checks\end_to_end_check.py
```

starts the engine with both streams in shared mode and the gateway, connects as the page does, checks the messages,
and plays a tone at −36 dBFS from the speakers to the microphone for about four seconds: the level at its frequency
with the tone on and off, and after a change of frequency. It stops the engine with the `shutdown` command at the end.
