# Engine

The native part of the measurement program: capture, the ring buffer that keeps every sample's index, the shared
memory that clients read, and the streaming processing. The structure it follows (processes, threads, shared memory,
commands, errors, checks and the order of work) is in `../notes/framework/framework_plan.md`, which also reports the
first build and its tests (Section 16). The code is C++ written close to C: plain structures and free functions,
memory allocated when a stream is opened, the standard library only where it removes work (`std::vector`,
`std::atomic`, `std::thread`), no exceptions across module boundaries.

## What is here

| File | Content |
|---|---|
| `src/sample.h`, `.cpp` | The ring's sample type `sample_t` (32-bit float for now) and the conversions from the device formats |
| `src/ring.h` | Sample ring on caller-supplied memory: 64-bit counts, hold and refusal for the lossless reader, gap filling, and the lossy copy for readers the writer does not wait for |
| `src/block_log.h` | One 32-byte record per packet, the record ring, and the split of a range into continuous pieces of data |
| `src/events.h` | Event ring with several writers |
| `src/seqlock.h` | Sequence count for records with one writer and many readers |
| `src/shm_layout.h` | The shared structures: control mapping (header, state record, events) and stream mapping (header, block records, samples) |
| `src/shm_win.cpp`, `.h` | Named shared-memory mappings on Windows |
| `src/ingest.cpp`, `.h` | Everything done with a packet: index, tolerance for jittering positions, dropping of repeated packets, gaps, refusal, sessions, block records |
| `src/test_source.cpp`, `.h` | Synthetic packets with tones, noise, jittering positions and injected faults, fed to the same ingest |
| `src/fft.cpp`, `.h` | Real FFT behind a plan-and-execute interface, implemented with pocketfft |
| `src/spectrum.cpp`, `.h` | Streaming averaged spectrum (Welch), with the conventions of `scipy.signal.welch` |
| `src/stream_reader.h` | Reader of a stream mapping: new frames, missed frames, continuous pieces |
| `src/engine_host.cpp`, `.h` | The engine's start-up: mappings, ingest set-up, heartbeat, state record |
| `src/wasapi_devices.cpp`, `.h` | Endpoints, mix format, device periods, formats accepted in exclusive mode |
| `src/wasapi_stream.cpp`, `.h` | Capture stream in exclusive or shared mode, event- or timer-driven, and the capture loop |
| `src/nco.h` | 64-bit integer oscillator and an interpolated cosine table |
| `tools/device_lister.cpp` | Lists the endpoints and what they accept; `--buffers` probes the exclusive-mode buffer limits |
| `apps/fft_demo.cpp` | Acquire-and-FFT console demo built from the modules above |
| `checks/core_checks.cpp` | Plain check runner of the portable core (no audio device needed) |
| `checks/welch_reference_check.py` | The demo's spectrum against `scipy.signal.welch` on the same frames |
| `third_party/pocketfft/` | pocketfft's header and licence (3-clause BSD), at a fixed upstream commit |
| `CMakeLists.txt`, `CMakePresets.json` | Build with CMake and Ninja; the build trees go to `%LOCALAPPDATA%\soundcard-engine-build\` |

## Tools

- **Visual Studio 2026** (Community, or the Build Tools) with the workload **Desktop development with C++**, which
  brings the MSVC compiler, CMake, Ninja and a **Windows SDK**, plus the component **C++ AddressSanitizer** for the
  `msvc-asan` preset. The Windows SDK is required even for the portable checks, since the headers and libraries of the
  C runtime (UCRT) are part of it. The first build used Visual Studio 18.12, MSVC 14.52 and Windows SDK 10.0.28000.
- **Git**, for the repository; the Anaconda Python with NumPy and SciPy for `welch_reference_check.py`.
- Optional: **WSL2** (`wsl --install` in an administrator PowerShell) for the `linux-tsan` preset, since
  ThreadSanitizer does not run on Windows.

## Building and checking on Windows

From a "Developer PowerShell for VS" window, in this folder:

```powershell
cmake --preset msvc-debug
cmake --build --preset msvc-debug
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\core_checks.exe"
```

The preset `msvc-asan` builds the same targets with AddressSanitizer; its programs need the folder of the
AddressSanitizer runtime DLL on the path, which the developer window provides. Visual Studio can also open this folder
directly and offers the presets in its toolbar.

## Running

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\device_lister.exe"
```

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\fft_demo.exe" --exclusive --event --seconds 10
```

`fft_demo --help` lists the options: the endpoint, exclusive or shared mode, event- or timer-driven waiting, rate,
channels and format, buffer and poll interval, FFT length, overlap and window, run time, ring length, the position
tolerance and whether repeated packets are kept, the test source with tones, noise and injected faults, and the output
folder. With `--out DIR --raw`, `checks/welch_reference_check.py DIR` compares the demo's spectrum with SciPy's.
Exclusive mode takes the input away from every other program while the demo runs.

Two driver behaviours seen on a built-in microphone in exclusive event-driven mode are handled by the ingest:
positions that jitter by a few tens of frames (taken as jitter within the tolerance, 1 ms by default) and packets
repeated bit for bit with an invented position (dropped). Both are counted and printed, and the block log written with
`--blocks` shows every one of them; the plan's Section 16 has the measurements.

## Drivers: WASAPI first, ASIO later

The engine uses WASAPI, which reaches a USB interface through the Windows driver stack: the maker's own driver if it is
installed, which takes precedence, and otherwise the USB Audio 2.0 class driver (`usbaudio2.sys`) that Windows ships
since Windows 10 version 1703 ([USB Audio 2.0 drivers](https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/usb-2-0-audio-drivers)).
No ASIO SDK is needed for it.

ASIO is planned under the ASIO SDK's GPLv3 option, which needs no agreement with Steinberg. A build that includes it is
distributed under GPLv3, with its source. To prepare it:

1. Download the SDK from <https://www.steinberg.net/asiosdk> and unpack it into `third_party/asiosdk/`, so that
   `third_party/asiosdk/common/asio.h` exists. The folder is ignored by git.
2. Configure with the preset `msvc-asio-debug` (or set `ENGINE_WITH_ASIO=ON` and, for another location,
   `ASIO_SDK_DIR`). Nothing uses the SDK yet; the option only checks that it is in place.
3. Under both of the SDK's licences, Steinberg's trademark rules apply: no "ASIO" in the product name, the sentence
   "ASIO is a registered trademark of Steinberg Media Technologies GmbH." in the credits and documentation, and the
   ASIO logo in the dialog that switches ASIO on.

## Next steps

1. The recorder and the text log (step 3 of the plan), once the sample format and the recording format are chosen.
2. The ThreadSanitizer build in WSL2.
3. A run of the device lister and the demo on a USB audio interface.
4. The loopback probe: play a stimulus from the 64-bit oscillator and record it on both inputs.
5. The control server and the Python reader of the shared memory (step 5).
