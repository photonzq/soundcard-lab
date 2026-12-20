### 110.13 Phase 1 as built: the SDK 2.3.5's host files in the repository and the library asio_sdk

Phase 1 of Section 110.12 is built and merged into the main branch (48b25563). Steinberg's link led to version 2.3.5
of the SDK, not to the 2.3.4 that Sections 110.2 to 110.6 read, so its licence and guidelines were read again first
[L11]. Its licence still offers the Steinberg ASIO License or the GPL version 3, and its README the same rules for the
name and the logo; the Usage Guidelines of version 2.3.5 keep the sections that Section 110.5 cites (Sections 1 f, 2,
14 and 15). Two things are new. The SDK's helper files in `host/` (the driver list, the driver loader, the sample
conversions) now carry a licence of their own in each file, a BSD-style one that permits redistribution with the
copyright notice, the conditions and the disclaimer kept; only the interface in `common/` is under the dual licence.
And the README's answers about the proprietary licence say that the SDK must not be redistributed as a standalone
development kit; under the GPLv3 option, which the engine uses, the GPL governs the copy in the repository instead.

**What is in the repository.** `engine/third_party/asiosdk/` holds, unchanged, the interface `common/asio.h`,
`asio.cpp`, `asiosys.h` and `iasiodrv.h`, the helpers `host/asiodrivers.h` and `.cpp`, `host/ginclude.h` and
`host/pc/asiolist.h` and `.cpp`, the SDK's `LICENSE.txt`, `README.md` and `changes.txt`, and the logo that the README
shows. `SOURCE.md` beside them records the archive (`ASIO-SDK_2.3.5_2026-12-10.zip`, 8 658 065 bytes, SHA-256
`ef5c3d2d…8da6`), which files were taken and which were not: the files that build a driver, the samples, the sample
conversions and the documentation. The repository stores the files with LF line endings and a Windows checkout restores
the archive's CR LF; the stored content equals the archive's. `.gitignore` no longer ignores the folder.

**How the engine builds them.** With `ENGINE_WITH_ASIO`, `engine/cmake/asio_sdk/CMakeLists.txt` compiles
`common/asio.cpp`, `host/asiodrivers.cpp` and `host/pc/asiolist.cpp` into the static library `asio_sdk`, which the
Windows audio layer links, defining `SCM_ASIO` for its code; the option refuses a build that is not for Windows. The
library has a CMake directory of its own because the engine's directory-wide definitions include
`WIN32_LEAN_AND_MEAN`, which leaves the COM headers out of `<windows.h>`, and the SDK's interface derives from
`IUnknown` and its driver list calls `CLSIDFromString`; the first build failed on exactly that. The engine's own code
that includes the SDK's headers will include `<objbase.h>` first. The library is compiled with `/W4`, as the SDK's own
CMake files compile it, and gives no warning.

**The checks.** Three clean builds of the engine on the Windows computer, each with 0 warnings and 0 errors: the
build without ASIO and FFTW (`msvc-debug`, the program under the MIT licence alone, 52 steps), the build with ASIO
(`msvc-asio-debug`, 56 steps), and a release build with ASIO, FFTW and the static runtime as the package would make it
(58 steps). Nothing in the engine calls the SDK yet.

**Two points for the later phases.** The Usage Guidelines ask for the logo on every web page that shows the term ASIO
(Section 4) and in all product documentation, or else the attribution sentence (Section 1 c); the repository's notes
and README name ASIO and are shown as web pages where the repository is published, which phase 7 must take into
account. And the E2x2 was not connected when phase 1 was built: its ASIO driver is registered as "TOPPING Pro USB Audio
Device", and the probe of phase 2 needs the interface plugged in to read its sizes, rates, channels and latencies.
