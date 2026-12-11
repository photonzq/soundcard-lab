# Engine

The native part of the measurement program: capture and output, the ring buffer that keeps every sample's index, the
shared memory that clients read, and the streaming processing. The structure it follows (processes, threads, shared
memory, commands, errors, checks and the order of work) is in `../notes/framework/framework_plan.md`, which also
reports the first build and its tests (Section 16) and the output with its first tests (Section 18). The code is C++ written close to C: plain structures and free functions,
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
| `src/ingest.cpp`, `.h` | Everything done with a packet: index, tolerance for jittering positions, dropping of repeated packets and of stale buffers (the time rule), gaps, refusal, sessions, block records |
| `src/fft.cpp`, `.h` | Real FFT behind a plan-and-execute interface, implemented with pocketfft |
| `src/spectrum.cpp`, `.h` | Streaming averaged spectrum (Welch), with the conventions of `scipy.signal.welch` |
| `src/stream_reader.h` | Reader of a stream mapping: new frames, missed frames, continuous pieces |
| `src/engine_host.cpp`, `.h` | The engine's start-up: the control mapping with up to eight stream slots, a stream mapping per slot, the set-up of a capture ingest or a render output, heartbeat, state record |
| `src/wasapi_devices.cpp`, `.h` | Endpoints, mix format, device periods, formats accepted in exclusive mode |
| `src/wasapi_stream.cpp`, `.h` | Capture or render stream in exclusive or shared mode, event- or timer-driven; the capture loop, and the render loop with the detection of a late render thread |
| `src/nco.h` | 64-bit integer oscillator and an interpolated cosine table |
| `src/generator.cpp`, `.h` | Output signals as functions of the output index: tones by direct digital synthesis, stepped sine, noise; further kinds reserved |
| `src/output.cpp`, `.h` | The output side of a stream: frames from the generator, the level limit, the output ring and its block records, the skip after a late render thread |
| `src/demod.cpp`, `.h` | Demodulation of a stretch of input against an exact reference phase, with a Hann window |
| `src/xcorr.cpp`, `.h` | Delay between two signals by FFT cross-correlation, refined to a fraction of a frame |
| [Engine diagnostics archive](../notes/framework/scripts_archive/engine_diagnostics/) | Checks, endpoint and layout tools, synthetic packet source, FFT demo and loopback probe |
| `third_party/pocketfft/` | pocketfft's header and licence (3-clause BSD), at a fixed upstream commit |
| `CMakeLists.txt`, `CMakePresets.json` | Build with CMake and Ninja; the build trees go to `%LOCALAPPDATA%\soundcard-engine-build\` |

The command path (the command mapping, the directory mapping, changes of the generator while it plays, the helper
library for Python, the engine executable and their checks) has its own files, listed with their interfaces in
`../notes/framework/interfaces.md`, Section 1.

## Tools

- **Visual Studio 2026** (Community, or the Build Tools) with the workload **Desktop development with C++**, which
  brings the MSVC compiler, CMake, Ninja and a **Windows SDK**, plus the component **C++ AddressSanitizer** for the
  `msvc-asan` preset. The Windows SDK is required even for the portable checks, since the headers and libraries of the
  C runtime (UCRT) are part of it. The first build used Visual Studio 18.12, MSVC 14.52 and Windows SDK 10.0.28000.
- **Git**, for the repository; the Anaconda Python with NumPy and SciPy for `welch_reference_check.py`.
- Optional: **WSL2** (`wsl --install` in an administrator PowerShell) for the `linux-tsan` preset, since
  ThreadSanitizer does not run on Windows.

## Building and checking on Windows

Run the routine build from this folder in a Visual Studio Developer PowerShell. It builds the engine and the
shared-memory helper with their libraries.

```powershell
cmake --preset msvc-debug
cmake --build --preset msvc-debug
```

Build a check or diagnostic by naming its target. The `diagnostics` target builds the whole set.

```powershell
cmake --build --preset msvc-debug --target core_checks
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\core_checks.exe"
```

The preset `msvc-asan` builds the same targets with AddressSanitizer; its programs need the folder of the
AddressSanitizer runtime DLL on the path, which the developer window provides. Visual Studio can also open this folder
directly and offers the presets in its toolbar.

## Setting up a Linux machine

The engine and the gateway build on Linux with gcc, CMake and Ninja (framework_plan.md, Section 37). These steps set up
an Ubuntu 24.04 machine; other distributions name the packages alike.

1. **Packages.** CMake, Ninja, git and pkg-config build the programs; the ALSA headers are those of the audio layer, the
   D-Bus headers those of the optional real-time service, and the HDF5 headers those of the gateway's HDF5 export.

   ```bash
   sudo apt update
   sudo apt install -y cmake ninja-build git pkg-config libasound2-dev libdbus-1-dev libhdf5-dev
   ```

2. **Real-time priority.** The capture and render threads ask for real-time priority (`SCHED_FIFO`), which Linux gives
   only to users allowed it. Add the user to the `audio` group and let the group raise threads to priority 95 and lock
   memory:

   ```bash
   sudo usermod -aG audio "$USER"
   printf '@audio - rtprio 95\n@audio - memlock unlimited\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
   ```

   The limit applies from the next login (a new SSH session counts). Check it there: `ulimit -r` prints 95 and
   `id -nG` lists `audio`. Without it the engine runs at normal priority and says so.

3. **A build folder on another drive (optional).** The presets build into `~/soundcard-engine-build` and
   `~/soundcard-gateway-build`. On a machine whose system drive is small, make them links to a folder on a larger drive,
   for example a USB drive formatted as btrfs with compression, which holds build trees in about half the space:

   ```bash
   sudo apt install -y btrfs-progs
   lsblk -o NAME,SIZE,MODEL                     # find the drive, here /dev/sdb with one partition /dev/sdb1
   udisksctl unmount -b /dev/sdb1               # if the desktop mounted it
   sudo mkfs.btrfs -f -L artifacts /dev/sdb1    # erases the drive
   sudo mkdir -p /mnt/artifacts
   echo "UUID=$(sudo blkid -s UUID -o value /dev/sdb1) /mnt/artifacts btrfs noatime,compress=zstd:1,nofail,x-systemd.device-timeout=10s 0 0" | sudo tee -a /etc/fstab
   sudo systemctl daemon-reload && sudo mount /mnt/artifacts && sudo chown "$USER": /mnt/artifacts
   mkdir -p /mnt/artifacts/scm/engine-build /mnt/artifacts/scm/gateway-build
   ln -s /mnt/artifacts/scm/engine-build ~/soundcard-engine-build
   ln -s /mnt/artifacts/scm/gateway-build ~/soundcard-gateway-build
   ```

   `nofail` lets the machine start without the drive. To give the drive up, unmount it, delete its line from
   `/etc/fstab` and run `sudo systemctl daemon-reload`.

## Building and checking on Linux

From this folder, configure and build with the Linux presets, then run the check programs:

```bash
cmake --preset linux-release
cmake --build --preset linux-release --target diagnostics
cd ~/soundcard-engine-build/linux-release && ./core_checks && ./command_checks && ./dsp_checks && ./meters_checks && ./pass_checks
```

The preset `linux-debug` builds without optimisation and `linux-tsan` with ThreadSanitizer. The engine program itself
builds on Linux once its ALSA layer is in place (framework_plan.md, Section 37).

## Running

Build any archived tools you need before running them.

```powershell
cmake --build --preset msvc-debug --target device_lister fft_demo loopback_probe
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\device_lister.exe"
```

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\fft_demo.exe" --exclusive --event --seconds 10
```

`fft_demo --help` lists the options: the endpoint, exclusive or shared mode, event- or timer-driven waiting, rate,
channels and format, buffer and poll interval, FFT length, overlap and window, run time, ring length, the position
tolerance and whether repeated packets are kept, the test source with tones, noise and injected faults, and the output
folder. With `--out DIR --raw`, the [Welch reference check](../notes/framework/scripts_archive/engine_diagnostics/welch_reference_check.py)
compares the demo's spectrum with SciPy's.
Exclusive mode takes the input away from every other program while the demo runs.

Two driver behaviours seen on a built-in microphone in exclusive event-driven mode are handled by the ingest:
positions that jitter by a few tens of frames (taken as jitter within the tolerance, 1 ms by default) and packets
repeated bit for bit with an invented position (dropped). Both are counted and printed, and the block log written with
`--blocks` shows every one of them; the plan's Section 16 has the measurements. A third behaviour, seen in
timer-driven exclusive mode during the loopback tests, is a whole buffer of stale frames handed over a fraction of a
millisecond after the previous packet. The time rule drops such a packet when its position advance and its time stamp
disagree by more than a tolerance (5 ms in the demo and the probe), and fills the frames the device really lost with
zeros, so that the index stays on the device's clock (the plan's Sections 4 and 18).

```powershell
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\loopback_probe.exe" --queue-ms 20 --out C:\temp\probe_run
```

`loopback_probe --help` lists the options: the two endpoints, shared or exclusive mode for each, event- or
timer-driven waiting, the device period, the output queue, the stimulus level and the level limit, the stepped sine's
steps, settling time, measuring window, ramps and gaps, the noise bursts, the input channel, the recorded reference on
a second input, and a deliberate stall of the render thread. The output folder must exist; the probe writes the
response per step, a summary, the correlation curves and both block logs. On a laptop it plays through the built-in
loudspeakers, so it is audible.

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
3. A run of the device lister, the demo and the loopback probe on a USB audio interface, with a cable from an output
   to an input: the offset over hours and across restarts, the reference recorded on a second input, and the time
   rule against real stale buffers if they come.
4. The sweep as the next kind of generator source, then the maximum-length sequence, sampled waveforms and the
   playback ring for signals computed by a client.
