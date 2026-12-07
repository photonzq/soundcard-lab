# Engine prototype

The native part of the measurement program: capture, the ring buffer that keeps every sample's index, and the
streaming processing. The design is in `../notes/Soundcard_measurement_apps_survey.md`, Sections 13.5 to 13.13, and
the structure the code follows (processes, threads, shared memory, commands, errors, checks and the order of work) in
`../notes/framework_plan.md`. The code is C++ written close to C: plain structures and functions, memory allocated once at start-up, the standard
library where it helps (`std::vector`, `std::atomic`, `std::thread`).

## What is here

| File | Content |
|---|---|
| `src/ring.h` | Single-producer, single-consumer sample ring with 64-bit absolute frame counts, gap filling and refusal instead of overwriting (Section 13.13) |
| `src/nco.h` | 64-bit integer oscillator and a 4096-entry cosine table with linear interpolation (Section 13.13, Table 24) |
| `checks/core_checks.cpp` | Plain check runner for the two headers: wrap-around, counts above 2^32, gap filling, two threads, oscillator frequency and table error |
| `CMakeLists.txt`, `CMakePresets.json` | Build with CMake and Ninja; the presets put the build trees under `%LOCALAPPDATA%\soundcard-engine-build\`, outside the synchronised folder |

The code has not been compiled yet.

## Tools

- **Visual Studio 2026** (Community, or the Build Tools) with the workload **Desktop development with C++**. It
  installs the MSVC compiler, the C++ CMake tools and a **Windows SDK**. The Windows SDK is required even for the
  portable checks: the headers and libraries of the C runtime (UCRT) are part of it
  ([CRT library features](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features)). The audio
  prototypes also need its WASAPI headers (`audioclient.h`, `mmdeviceapi.h`) and `avrt.h` with `Avrt.lib` for MMCSS
  thread priority ([AvSetMmThreadCharacteristics](https://learn.microsoft.com/en-us/windows/win32/api/avrt/nf-avrt-avsetmmthreadcharacteristicsw)).
  If headers such as `ctype.h` are missing after installation, re-select the Windows SDK under "Individual components".
- **Git**, for the repository.
- Optional: **WSL2** (`wsl --install` in an administrator PowerShell) for the `linux-tsan` preset, since ThreadSanitizer
  does not run on Windows.

## Building on Windows

From a "Developer PowerShell for VS" window (which puts the compiler on the path), in this folder:

```powershell
cmake --preset msvc-debug
cmake --build --preset msvc-debug
& "$env:LOCALAPPDATA\soundcard-engine-build\msvc-debug\core_checks.exe"
```

The preset `msvc-asan` builds with AddressSanitizer. Visual Studio can also open this folder directly and offers the
presets in its toolbar.

## Drivers: WASAPI first, ASIO later

The first prototypes use WASAPI, which reaches a USB interface through the Windows driver stack: the maker's own driver
if it is installed, which takes precedence, and otherwise the USB Audio 2.0 class driver (`usbaudio2.sys`) that Windows
ships since Windows 10 version 1703 ([USB Audio 2.0 drivers](https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/usb-2-0-audio-drivers)).
No ASIO SDK is needed for these steps.

ASIO is planned under the ASIO SDK's GPLv3 option, which needs no agreement with Steinberg. A build that includes it is
distributed under GPLv3, with its source. To prepare it:

1. Download the SDK from <https://www.steinberg.net/asiosdk> and unpack it into `third_party/asiosdk/`, so that
   `third_party/asiosdk/common/asio.h` exists. The folder is ignored by git.
2. Configure with the preset `msvc-asio-debug` (or set `ENGINE_WITH_ASIO=ON` and, for another location,
   `ASIO_SDK_DIR`). Nothing uses the SDK yet; the option only checks that it is in place.
3. Under both of the SDK's licences, Steinberg's trademark rules apply: no "ASIO" in the product name, the sentence
   "ASIO is a registered trademark of Steinberg Media Technologies GmbH." in the credits and documentation, and the
   ASIO logo in the dialog that switches ASIO on (notes, Section 10).

## Next prototypes

1. A device lister: endpoints, their exclusive-mode formats, default and minimum device periods.
2. A capture probe: exclusive-mode capture into the ring, logging every packet's device position, time stamp and
   flags, for the gapless-capture test of Section 12.10.
3. A loopback probe: play a stimulus from the 64-bit oscillator and record it on both inputs, to measure the
   output-to-input offset and the delay between the two input channels (Section 13.13).
4. An ASIO host probe with the same logging, built with `msvc-asio-debug`, for interfaces whose maker offers only an
   ASIO driver.
