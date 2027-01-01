# Building and checking

This guide builds the program from a clean computer, on Windows and on Linux, and runs its checks. It separates the
checks that need no sound card, which a build server can run on every commit, from the live checks, which need a sound
card and stay a manual step. The program has three compiled parts: the engine (`engine/`), the gateway and its recorder
(`gateway/`), and, for a package, the launcher `soundcardlab` (`launcher/`). The pages (`frontend/web`) are served as
they are.

## Tools

**Windows** (10 or 11, 64-bit):

- Visual Studio 2022 or newer with the "Desktop development with C++" workload, which brings the compiler, CMake and
  Ninja. `build.ps1` sets up the compiler's environment itself; the commands by hand below run in a "Developer
  PowerShell for VS" window, or in any shell after Visual Studio's `vcvars64.bat` has set it up.
- Optional, for the checks only: Node.js (a current long-term release; the checks are run with Node.js 24) for the
  page checks, and Python 3 with NumPy, SciPy, aiohttp and psutil for the Python checks (h5py and Pillow for two of
  them); the render checks also need Microsoft Edge or Google Chrome.

**Linux** (any mainstream 64-bit distribution): a C++20 compiler (gcc 10 or Clang 10 and newer), CMake 3.25 or newer,
Ninja, git, pkg-config, and the development files of ALSA and, for HDF5 exports, of HDF5; "What an Ubuntu machine
needs" below lists every package by purpose, and "A fresh Linux machine, step by step" gives the whole sequence.
`engine/README.md`, "Setting up a Linux machine", step 1, gives the one install command for Ubuntu and Debian, Fedora,
Arch and openSUSE; steps 2 to 5 set up real-time priority, build folders on a larger drive, a headset microphone the
BIOS leaves undeclared, and a math font, none of which a build needs.

**Python is not needed to build or run the program.** No build step uses it. It serves the checks, the profiling
tools, the package checks, and two generators of page assets that are kept in the repository and run only when those
assets change: `frontend/tools/make_icon_font.py` (fontTools, with Brotli for WOFF2) writes the icon font
`frontend/web/fonts/scm-icons.woff2`, and `frontend/tools/make_colormaps.py` (matplotlib) writes the spectrogram's
colour maps `frontend/web/colormaps.js`.

## What an Ubuntu machine needs

Every package, by what it is for; the names and versions are Ubuntu 24.04's, read from its package index. Debian names
them alike; releases from before the 2024 change to 64-bit time (Ubuntu 22.04, Debian 12) name the run-time libraries
without `t64` (`libasound2`). Only the first group is needed to build; a desktop installation already has most of the
running groups.

| For | Packages | What uses them |
|---|---|---|
| Building (needed) | `build-essential` (gcc 13), `cmake` (3.28; 3.25 or newer is needed), `ninja-build`, `git`, `pkg-config`, `libasound2-dev` | The compilers, CMake presets, Ninja; git for the build's version and `build-info.txt`; the engine's ALSA audio layer, found through pkg-config |
| Announcing on the network (optional) | `libavahi-client-dev` to build; `avahi-daemon` and `libavahi-client3` to run, which a desktop installation has | The gateway's announcement by mDNS (`gateway/src/announce_linux.cpp`; interfaces.md, Section 8.9), through Avahi, loaded when the gateway starts; without the headers the gateway builds without it and says so when it starts, and without Avahi on the computer it runs unannounced; `-DSCM_MDNS=OFF` builds it without the announcement on any system |
| HDF5 exports (optional) | `libhdf5-dev` | The gateway's HDF5 snapshots and recording exports; without it the gateway builds without them (raw, WAV, RF64 and CSV remain). `build.sh` links the static HDF5 of `~/soundcard-deps` instead when it is there |
| Running | `libasound2t64`, and `libhdf5-103-1t64` for a build with the system's HDF5 (both come with the `-dev` packages) | The programs' shared libraries |
| Running, the engine's PipeWire features | `pipewire-bin`, `wireplumber` | `pw-dump`, `pw-cli` and `wpctl`, which the engine runs to see and set the desktop's sound server; without them it still measures and names the missing tool |
| Running, `start.sh` and the launcher | `xdg-utils`, `util-linux`, `procps` | `xdg-open` opens the page, `setsid` gives the programs their own session, `pgrep` finds an engine that already runs |
| The page checks (optional) | `nodejs` | `frontend/checks/*_check.js`; Ubuntu 24.04's Node.js is 18.19, while the checks are run with Node.js 24, so a newer one (from nodejs.org or NodeSource) is the tested choice |
| The Python checks (optional) | `python3-numpy`, `python3-scipy`, `python3-aiohttp`, `python3-psutil`; `python3-h5py` (`files_live_check.py`) and `python3-pil` (`all_pages_render_check.py`) | The check library `frontend/scm_client` and the checks in `frontend/checks` |
| The render checks (optional) | Google Chrome (Google's `.deb`) or Chromium (`chromium-browser`, a snap on Ubuntu) | The headless browser of the render and live checks (`SCM_BROWSER` names another) |
| Regenerating page assets (optional) | `python3-fonttools`, `python3-brotli`; `python3-matplotlib` | `make_icon_font.py` and `make_colormaps.py` above |
| FFTW and zlib-ng (optional) | none from the distribution | `packaging/build_deps_linux.sh` builds both into `~/soundcard-deps`; `build.sh` links them when they are there: FFTW for the double-precision FFT of the engine and the gateway (without it pocketfft), zlib-ng for the persistence pictures (without it the zero-run coding alone) |
| oneMKL instead of FFTW (optional) | none from the distribution | conda's `mkl-devel` in `~/soundcard-deps/install/mkl`; `build.sh --mkl on` links it ("oneMKL instead of FFTW" below) |
| Packages (optional) | `wget` or `curl`, `tar`, `coreutils` | `packaging/build_deps_linux.sh` downloads zlib, HDF5, FFTW and zlib-ng and checks their SHA-256 |
| The page's formulas (optional) | `fonts-lmodern` | A full math font for a Linux computer that shows the pages |

D-Bus is not needed: the engine raises its audio threads to real-time priority itself, within the limit that step 2
of "A fresh Linux machine" grants, and links no D-Bus library (`ldd` lists only ALSA and the C and C++ libraries).
The gateway links none either: Avahi's client library, which talks to `avahi-daemon` over D-Bus, is loaded when the
gateway starts, and only where it is installed.

In one command, everything above for building, running and the checks except Node.js 24 and Chrome:

```bash
sudo apt install -y build-essential cmake ninja-build git pkg-config libasound2-dev libhdf5-dev libavahi-client-dev \
    avahi-daemon pipewire-bin wireplumber xdg-utils python3-numpy python3-scipy python3-aiohttp python3-psutil python3-h5py \
    python3-pil
```

## A fresh Linux machine, step by step

These steps take a fresh Ubuntu or Debian machine to a running program; Fedora, Arch and openSUSE differ only in the
package names of step 1, which `engine/README.md`, "Setting up a Linux machine", step 1, gives.

1. The build tools and libraries:

   ```bash
   sudo apt update
   sudo apt install -y build-essential cmake ninja-build git pkg-config libasound2-dev libhdf5-dev
   ```

   These build the program; "What an Ubuntu machine needs" above lists what the checks and the other optional parts
   add.

   CMake must be 3.25 or newer (`cmake --version`): Ubuntu 24.04 and Debian 12 have it, while Ubuntu 22.04's 3.22 is
   too old, and there `python3 -m pip install --user cmake` or Kitware's own package repository gives a newer one. The
   engine also runs PipeWire's tools `pw-dump`, `pw-cli` and `wpctl` (packages `pipewire-bin` and `wireplumber`), which a
   desktop installation has; without them the program still measures, and the engine names the missing tool and what is
   lost.

2. The right to give the audio threads real-time priority, once per machine; it applies from the next login, and a new
   SSH session counts as one:

   ```bash
   sudo usermod -aG audio "$USER"
   printf '@audio - rtprio 95\n@audio - memlock unlimited\n' | sudo tee /etc/security/limits.d/95-audio-rt.conf
   ```

3. The source:

   ```bash
   git clone https://github.com/photonzq/soundcard-lab.git
   cd soundcard-lab
   ```

4. The engine and the gateway, into `~/soundcard-engine-build/linux-release` and
   `~/soundcard-gateway-build/linux-release`:

   ```bash
   (cd engine && cmake --preset linux-release && cmake --build --preset linux-release)
   (cd gateway && cmake --preset linux-release && cmake --build --preset linux-release)
   ```

5. The start, from the clone's root:

   ```bash
   ./start.sh
   ```

   It starts both programs and opens `http://127.0.0.1:8765/` in the machine's browser (`--no-browser` on a machine
   without a screen). The gateway prints the addresses where other computers and phones open the page, since it
   listens on every network interface; `--local-only` keeps the page to this machine. `--shared` shares the sound card
   with the desktop's other programs; without it the engine opens the card exclusively. Ctrl+C stops both.

A development build runs from its clone: the gateway serves the pages from the clone's `frontend/web`, so the clone stays
where it is. To install a copy that runs on its own from any folder, build a package (below, "A package to
redistribute") and unpack it where it should live, for example in the home folder:

```bash
tar xzf ~/soundcard-package-build/linux/soundcardlab-<version>-linux-x86_64.tar.gz -C ~
~/soundcardlab-<version>-linux-x86_64/soundcardlab
```

Steps 3 to 7 of the engine README's machine set-up are optional: build folders on a larger drive, a headset microphone
the BIOS leaves undeclared, a math font for the formulas, Wi-Fi power saving, and, with a Topping E2x2, the USB audio
driver's flag that starts its playback first, without which it inserts silence into its playback now and then.

## A development build

The engine and the gateway are separate CMake projects, each with its presets. A development build compiles in the
source tree's `frontend/web` as the gateway's last place to look for the pages, so it runs straight from the build
folders.

**In one command.** `build.ps1` (Windows) and `./build.sh` (Linux) at the repository's root do the steps below, by
hand or on a build server. By default they build only the programs themselves (the engine, the gateway and the
recorder) with the release preset; the checks, a development aid, are built only on request. On Windows the script
finds Visual Studio's C++ tools itself when the shell has none, so it runs from an ordinary PowerShell. Both scripts
check that the programs start, and write `build-info.txt` into each build folder: the commit (and whether it had
uncommitted changes), the time, the versions of CMake, Ninja and the compiler, the flags, the libraries' versions,
the SHA-256 of each program and the number of compiler warnings, so that a build can be traced and repeated. The
warnings are counted in what the run compiled: Ninja recompiles only what changed, so a full count needs `-Fresh`
(`--fresh`); the scripts print the count at the end, and say so. Their options:

| `build.ps1` | `build.sh` | What it does |
|---|---|---|
| (Linux only) | `--compiler gcc` | The compiler: `gcc` (the default) the system's; `clang` LLVM's clang with its linker lld, the preset then `linux-clang-release` and the dependency folder `soundcard-deps/install-clang` unless given (below, "A build with LLVM") |
| `-Preset msvc-release` | `--preset linux-release` | The preset of both projects (the default shown); `msvc-debug` or `linux-debug` builds with debugging |
| `-Hdf5 auto` | `--hdf5 auto` | HDF5 exports: `auto` (the default) links the static HDF5 and zlib of the dependency folder when it is there, else the HDF5 CMake finds, else none; `static`, `shared` and `off` choose one. A build folder configured with another linkage is configured afresh |
| `-Fftw auto` | `--fftw auto` | FFTW for the double-precision transforms of the engine and the gateway: `auto` (the default) links the dependency folder's static FFTW when it is there, else pocketfft; `on` requires it, `off` leaves it out |
| `-Mkl off` | `--mkl off` | oneMKL instead of FFTW for the double-precision transforms, dynamically linked (below, "oneMKL instead of FFTW"): `off` (the default) leaves it out; `on` links it and leaves FFTW out |
| `-MklDir DIR` | `--mkl-dir DIR` | oneMKL's folder for `-Mkl on` (default `mkl` in the dependency folder) |
| `-Asio off` | (Windows only) | The engine with the ASIO drivers among its devices (below, "ASIO"): `off` (the default) leaves ASIO out; `on` builds it in, and the build is then distributed under the GPL version 3 |
| `-ZlibNg auto` | `--zlib-ng auto` | zlib-ng for the persistence pictures (deflate after the zero-run coding, interfaces.md Section 24.5): `auto` (the default) links the dependency folder's static zlib-ng when it is there; `on` requires it, `off` leaves it out |
| `-DepsDir DIR` | `--deps DIR` | The dependency folder with `hdf5/`, `zlib/`, `fftw/` and `zlib-ng/` (default `SOUNDCARD_DEPS`, else `soundcard-deps/install` in the home folder), as `packaging/build_deps_*` builds it |
| `-Checks` | `--checks` | Also builds the engine's diagnostics and the gateway's check programs |
| `-RunChecks` | `--run-checks` | Builds and runs the checks that need no sound card (below): the engine's diagnostics, every gateway check program, and the page checks where Node.js is found; exits with 1 if any failed |
| `-Fresh` | `--fresh` | Configures both projects from scratch |

On Windows a shared HDF5 library needs its DLLs on the `PATH` whenever the gateway runs; an HDF5 that CMake finds in
another program's installation (a Python distribution's, for example) is usually not on it, and the gateway then stops
at start for want of `hdf5.dll`. The static build avoids that: with the dependency folder built once
(`packaging\build_deps_windows.cmd`), `build.ps1` links HDF5 and zlib statically, with the static C runtime they were
built with, and the gateway needs no DLL beyond Windows' own. A program that links the folder's FFTW or zlib-ng uses
the static C runtime too, the engine included.

**By hand on Windows**, from the repository's root:

```powershell
Push-Location engine; cmake --preset msvc-release; cmake --build --preset msvc-release; Pop-Location
Push-Location gateway; cmake --preset msvc-release; cmake --build --preset msvc-release; Pop-Location
```

The programs land in `%LOCALAPPDATA%\soundcard-engine-build\msvc-release` and
`%LOCALAPPDATA%\soundcard-gateway-build\msvc-release`. The presets `msvc-debug` (and, for the engine, `msvc-asan` with
AddressSanitizer) build the same into folders of their own names.

**By hand on Linux**, from the repository's root:

```bash
(cd engine && cmake --preset linux-release && cmake --build --preset linux-release)
(cd gateway && cmake --preset linux-release && cmake --build --preset linux-release)
```

The programs land in `~/soundcard-engine-build/linux-release` and `~/soundcard-gateway-build/linux-release`; the
presets `linux-debug` (and `linux-tsan` for the engine) build the same into folders of their own names, and
`linux-clang-release` with LLVM's clang and lld ("A build with LLVM" below).

**Compiler settings.** The release presets take CMake's release flags: `/O2 /Ob2` with MSVC, its highest general
optimisation (MSVC has no higher level), and `-O3` with gcc and Clang, with the projects' warning flags. Nothing beyond
that is set: no whole-program optimisation (`/GL` with `/LTCG`, or `-flto`), no instruction set beyond the processor
family's baseline (SSE2 on x86-64, so no `/arch:AVX2` or `-march=native`), and no relaxed floating point (`/fp:fast`,
`-ffast-math`). The reasons are measured: in the performance review (`notes/framework/performance_review.md`) the engine
took 1 to 5 % of a core and the gateway 1.3 to 4 % across the pages and loads measured, while the browser drawing the
pages took 60 to 185 %, which no compiler setting of these programs changes. A newer instruction set would stop the
programs on processors without it, relaxed floating point would change measured values and the checks' reference data,
and whole-program optimisation lengthens every build for little on such loads. A setting is worth trying only where a
profile shows these programs' own processor time to matter, and then measured before and after. The package build on
Linux (the root `CMakeLists.txt`) adds `-ffunction-sections -fdata-sections` and the linker's `--gc-sections`, so that
the linker drops the functions and data that nothing reaches, as MSVC's `/OPT:REF` does on Windows: the Linux archive is
22 % smaller with it (`notes/framework/framework_plan.md`, Section 43.3, item 4).

The gateway builds HDF5 exports when CMake finds HDF5's C library and builds without them otherwise
(`gateway/README.md`, "HDF5 exports").

## oneMKL instead of FFTW

The double-precision transforms of the engine and the gateway (`engine/src/fft.h`) can come from Intel's oneMKL instead
of FFTW. FFTW stays the default; a build with oneMKL links its single dynamic library `mkl_rt` and copies the libraries
that `mkl_rt` loads beside the programs, so that the programs and the checks start from the build folders
(`notes/framework/framework_plan.md`, Section 94). oneMKL is under the Intel Simplified Software License (October 2022),
which allows the binaries to be used and passed on unmodified with Intel's notice and terms; it is not open source, and
a build with it holds no GPL code. The package scripts (below) build with FFTW only.

**1. Install oneMKL's development files** into the dependency folder, once, with conda (Anaconda or Miniconda). On
Windows, in a PowerShell where `conda` runs (an Anaconda prompt, or `conda.bat` from the installation's `condabin`):

```powershell
conda create -y -p "$env:USERPROFILE\soundcard-deps\install\mkl" mkl-devel=2025.0.0
```

On Linux:

```bash
conda create -y -p ~/soundcard-deps/install/mkl mkl-devel=2025.0.0
```

The package `mkl-devel` brings `mkl` (the run-time libraries), `mkl-include` (the headers) and the import libraries.
The folder takes 557 MB on Windows and 759 MB on Linux. Another version works the same; the one above is the one
checked. An installation of Intel's oneMKL itself (the oneAPI installer) should serve as well, given by its folder with
`-MklDir` or `--mkl-dir` (for example `C:\Program Files (x86)\Intel\oneAPI\mkl\latest` or
`/opt/intel/oneapi/mkl/latest`), but that has not been tried.

**2. Build with it:**

```powershell
.\build.ps1 -Mkl on -RunChecks
```

```bash
./build.sh --mkl on --run-checks
```

`-Mkl on` (`--mkl on`) takes oneMKL from `mkl` in the dependency folder, or from `-MklDir` (`--mkl-dir`), and leaves
FFTW out; it refuses `-Fftw on` (`--fftw on`) and stops, naming the folder, when oneMKL's headers are not there. CMake
takes it through the options `ENGINE_MKL` and `GATEWAY_MKL` and the folder `MKL_ROOT` (`engine/cmake/scm_mkl.cmake`),
which a build by hand gives as `-DENGINE_MKL=ON -DMKL_ROOT=<folder>` and `-DGATEWAY_MKL=ON -DMKL_ROOT=<folder>`.

**3. What the build does.** The programs link `mkl_rt` and choose oneMKL's sequential layer when they start, so that a
transform runs on the thread that calls it and needs neither OpenMP nor TBB. The build copies seven libraries of oneMKL
into both build folders: `mkl_rt`, `mkl_core` and `mkl_sequential`, and `mkl_def`, `mkl_mc3`, `mkl_avx2` and
`mkl_avx512`, of which `mkl_rt` loads the one for the processor; together about 280 MB per folder. On Windows they are
the DLLs of the folder's `Library\bin` (`mkl_rt.2.dll` and so on), each importing only Windows' `KERNEL32.dll`, and the
programs link `mkl_rt.lib`. On Linux they are the folder's `lib/libmkl_rt.so.2` and so on, and `libmkl_intel_lp64.so.2`
as well, the LP64 interface, which `mkl_rt` loads there as a library of its own (on Windows it is inside
`mkl_rt.2.dll`), with the link name `libmkl_rt.so` beside them, and the programs' run path names the build folder. The
programs then load oneMKL from their own folder, and on Linux the C++ library from the system: with conda's `lib` in the
run path, they had loaded the `libstdc++.so.6` and `libgcc_s.so.1` that conda installs beside oneMKL. The programs say
at start which transform they use (`FFT: oneMKL 2025.0.0, sequential`), `build-info.txt` says `fft: oneMKL, dynamic`
with the version, and `fft_checks` checks the transforms against a direct DFT and pocketfft, and that oneMKL uses one
thread.

**4. Back to FFTW.** A build folder keeps the choice until the next build changes it: `.\build.ps1` (`./build.sh`)
without `-Mkl on` configures it for FFTW again. The copied libraries stay in the folder, unused.

## ASIO

On Windows the engine can offer the ASIO® drivers installed on the computer among its devices
(`notes/framework/framework_plan.md`, Section 110): the Settings dialog lists each as "ASIO: " followed by its name, and
choosing one runs both the input and the output on that driver. It is built from the Steinberg ASIO SDK 2.3.5, whose
host files the repository holds in `engine/third_party/asiosdk` (`SOURCE.md` there records where they come from). The
SDK is used under its GPLv3 option, so a build with ASIO is distributed under the GNU General Public License, version 3.

`.\build.ps1 -Asio on` builds it; by hand, the engine's option `-DENGINE_WITH_ASIO=ON`, or the engine's preset
`msvc-asio-debug`. `build-info.txt` says `asio: on`. The Windows package (below) is built with it, and its `licenses/`
then holds the SDK's licence, its host files' notice and the GPLv3's text. Without the option ASIO is left out, and a
build without it and without FFTW holds no GPL code. ASIO is a registered trademark of Steinberg Media Technologies
GmbH.

## Starting a development build

On Windows, `start.ps1` at the repository's root starts the engine and the gateway from the release builds, opens the
page and stops both when the gateway ends (`frontend/README.md`, "Building and starting", lists its options). On Linux,
`./start.sh` at the repository's root does the same from the `linux-release` builds: Ctrl+C, closing the terminal, or
either program ending stops both, each as on its own Ctrl+C, and an engine that already runs is used and left running
(`./start.sh --help` lists its options: `--shared`, `--port`, `--local-only`, `--host`, `--ipv6`, `--no-browser`,
`--preset`, `--engine-arg`). Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux"
and "The gateway on Linux"). The page is `http://127.0.0.1:8765/` on the computer itself: the start scripts keep that
one port (the gateway's `--port-tries 1`), while the packages' launcher takes the next free one when another program
holds it and runs a copy of the program with an engine of its own for each launcher started
(`notes/framework/framework_plan.md`, Section 148).

The gateway listens on every network interface and prints at start the addresses where the page is opened, so another
computer or a phone opens it at `http://<this computer's address>:8765/`. It asks for no password: every device on those
networks can open the pages and control the instrument. On a network you do not trust, start with `--local-only`
(`start.ps1 -LocalOnly`), which keeps the gateway on 127.0.0.1, and reach it from another computer through an SSH
tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/` there). On Windows the
firewall asks once whether to let a newly built gateway through; on Linux a firewall such as ufw may need the port
opened. The gateway listens on IPv4 alone unless `--ipv6` (`start.ps1 -IPv6`) or an IPv6 address in `--host` asks for
IPv6 as well (`notes/framework/interfaces.md`, Section 8.9). The pages take the fonts of the computer whose browser
shows them: on
a Linux computer that shows them, a full math font is suggested for the formulas (`engine/README.md`, Linux set-up
step 5; on Ubuntu and Debian `sudo apt install -y fonts-lmodern`), and a Windows computer has one, Cambria Math. Over
Wi-Fi, switch off the wireless card's power saving on the computer that runs the gateway (the package READMEs and `engine/README.md`, Linux set-up step 6, show how): with it on, a quiet page waited up to 300 ms for the card to wake.

## A package to redistribute

A package is a folder that runs wherever it is unpacked (`notes/framework/framework_plan.md`, Section 38): the engine,
the gateway and the recorder in `bin/`, with the FFT library `scmfft` (`scmfft.dll`, `libscmfft.so`), the program's FFT
layer (`engine/src/fft.cpp`) with FFTW, which the engine and the gateway share (`SCM_FFT_SHARED`, on in the package
presets; `notes/framework/framework_plan.md`, Sections 178.4 to 178.6), the pages in `web/`, examples that use the
scripts the FRA page saves in `examples/` (`notes/framework/framework_plan.md`, Section 121), the licences in
`licenses/`, and the launcher `soundcardlab`, which measures FFTW's plans with that library before the engine starts
(Section 98), starts both programs, opens the page and stops both together. It links the C and C++ runtimes and HDF5,
FFTW and zlib-ng statically, FFTW into the FFT library alone, which exports the functions of `engine/src/fft.h` and
nothing of FFTW's. A development build (`build.ps1`, `build.sh`) links the FFT layer into each program instead, and its
engine estimates the plans its wisdom file lacks. FFTW is under the GNU General Public License (version 2 or later), so
the package as a whole is distributed under the GPL (`licenses/README.txt`). The Windows package's engine also offers
the ASIO drivers ("ASIO" above), from the ASIO SDK under its GPLv3 option, so that package is distributed under the GPL
version 3.

One script on each system builds the package from start to end. When one of the static libraries is missing, it builds
them first, downloading their source releases and checking their SHA-256 (that first run needs a network connection and
takes some minutes longer); when its build folder was set up from another copy of the sources, which CMake refuses, it
configures the folder afresh (`cmake --fresh`).

**Windows**: `packaging\build_package_windows.cmd`, from any console (a `.cmd` file, which PowerShell's policy for
scripts does not stop). It finds Visual Studio's C++ tools itself (vswhere, any edition), builds with the root preset
`package-windows` and writes `soundcardlab-<version>-windows-x64.zip` into
`%USERPROFILE%\soundcard-package-build\windows`. The libraries (zlib, HDF5, FFTW and zlib-ng) are built by
`packaging\build_deps_windows.cmd` into `%USERPROFILE%\soundcard-deps\install`, from the source releases it downloads
into that folder's `src` with Windows' own `curl` and checks with `certutil`.

**Linux**: `packaging/build_package_linux.sh`, which builds with the root preset `package-linux` and writes
`soundcardlab-<version>-linux-<processor>.tar.gz` into `~/soundcard-package-build/linux`; its libraries are built by
`packaging/build_deps_linux.sh` into `~/soundcard-deps/install` (it downloads with wget or curl). The package runs on
distributions whose glibc is at least as new as the build computer's, so an older build computer reaches more systems.

**The version.** A package is named by its build number and the commit it was built from,
`soundcardlab-1920-6b832661-windows-x64.zip`: the number of commits of that commit's history (`git rev-list --count
HEAD`), which every later commit on main raises, and the commit's first eight hexadecimal digits
(`packaging/scm_version.cmake`; `notes/framework/framework_plan.md`, Section 38.12). Changes not committed to the
program's sources add `.dirty`; changes to the notes, the checks or the documents at the root do not. The same pair,
`1920+6b832661`, is the package's `VERSION` file and `soundcardlab --version`, the Windows
programs' version resource (the number as the fourth part of the file version, 0.0.0.1920, in the file's
Properties), the gateway's version in the presets it saves and in the Settings dialog of every page, and the Android
app's version code and name. Built from a copy of the sources that is no git repository (an export), a build needs both
given, as the environment variables `SCM_BUILD_NUMBER` and `SCM_COMMIT` or as CMake options of those names; without
them it is named `unnumbered`.

**Debug files.** With `--debug-files` either script also compiles the programs with debug information (CMake's
option `SCM_DEBUG_FILES`, off by default while the program still changes quickly) and writes beside the package
`soundcardlab-<version>-<system>-debug.tar.gz` (`.zip` on Windows): each program's debug information in the package's
layout, by `objcopy --only-keep-debug` on Linux and the linker's PDB files on Windows, with a README. The package
carries no debug information either way (its Linux programs stripped, no PDB file in the Windows one, whose programs
hold only their PDB's name), and the code compiled is the same; the build takes longer, and turning the option on or
off compiles everything again. A crash report gives each frame as a module and an offset: on Linux
`addr2line -f -C -i -e bin/engine.debug <offset>` gives the function, file and line; on Windows the PDB files put
beside the programs let the report name them itself. The files fit their build alone, so they are kept beside each
release that is handed out, not in it (`notes/framework/framework_plan.md`, Section 43.3).

**Keep in mind:** the Windows PDB files contain the build computer's source folders, with the name of the user
who built them (`C:\Users\<name>\...`), and so do the crash reports read with them, which print each frame's
source file. Keep them private, or build the ones that are handed out where those folder names may be seen. The
Linux debug files name the sources only as `/src`, the build folder as `/build` and the home folder as `~`.

**The pages' scripts minified.** Both scripts minify the pages' scripts in the package with esbuild (CMake's option
`SCM_MINIFY_JS`, on by default; `notes/framework/framework_plan.md`, Sections 43.5 and 43.6): when the package is
assembled, `packaging/minify_web.cmake` runs esbuild once over every `web/*.js`, keeping the scripts' top-level names,
which they share with one another and with the pages, and writing only syntax that the browsers the pages need already
read (Chrome and Edge 114, Firefox 125, Safari 17, for the pages' popovers). esbuild need not be installed: the first
package build downloads the release that `minify_web.cmake` pins, the archive of esbuild's package for the computer
(Windows x64, Linux x64 or Linux arm64) from the npm registry, checks it against its SHA-512 and keeps its one program
in `soundcard-deps/esbuild` in the home folder, where later builds find it. esbuild runs only in the build, under the
MIT licence; the package does not carry it. `--no-minify` packs the scripts as they are, as does `-DSCM_MINIFY_JS=OFF`
with CMake itself, and `-DSCM_ESBUILD=<program>` names an esbuild of one's own in place of the download, for a computer
without a network connection or of another kind. `android/build_apk.sh` minifies the app's pages the same way and
takes `--no-minify` too. The repository's scripts stay as they are: the checks test them, before a package is made,
and a development build serves them. Minified, the 52 scripts take 1160.8 KiB in place of 2409.4 KiB, 405.3 KiB in
place of 736.8 KiB compressed; an error a browser reports from a package names a place in the minified script.

Unpacked anywhere, the zip runs by double-clicking `soundcardlab.exe`, and the archive for Linux with `./soundcardlab`.

The scripts can be run from any folder. `packaging/package_check_windows.py` and `packaging/package_check_linux.py`
take an archive, unpack it into a folder whose path holds spaces and letters beyond ASCII, check its layout, licences
and version, and start and stop the launcher three ways (framework_plan.md, Section 38.6). They start the engine in
shared mode, so they need an audio device.

## A build for Android phones

The engine, the gateway and the recorder build for phones with an arm64-v8a processor and Android 9 (API 28) or later,
each twice: as a program for runs from adb's shell, and as a library (`libengine.so`, `libgateway.so`,
`librecorder.so`) that the app's services load (`notes/framework/framework_plan.md`, Section 159). The FFT layer is a
library of its own, `libscmfft.so`, and the C++ runtime is the shared one, `libc++_shared.so`, which the APK carries
trimmed to what the libraries use, with LLVM's licence among the app's licences (Section 178.10). The build runs on a
Linux computer with an x86-64 processor, since the scripts are POSIX shell scripts and take the NDK's `linux-x86_64`
tools. After a build of HDF5 for the phone, once, one command builds everything: `android/build_apk.sh --build` runs
`build_android.sh`, which builds the programs and the libraries, and then makes the app's APK from them, the pages, the
licences and the app's Java classes. The two scripts also run one after the other.

### Setting up the build computer, once

These steps were followed on Ubuntu 24.04 LTS with the versions named; a newer release of each usually works.

1. The tools from the distribution: CMake (3.28.3 was used), Ninja (1.11.1), a JDK for `javac` and Android's `d8`
   (OpenJDK 17.0.21), `zip` and `unzip`, which put the APK together, and `curl`, with which
   `packaging/build_deps_android.sh` downloads HDF5's source:

   ```bash
   sudo apt update
   sudo apt install -y cmake ninja-build openjdk-17-jdk-headless zip unzip curl
   ```

2. The Android SDK's command-line tools (24.0 was used). Download the archive of the command-line tools for Linux from
   <https://developer.android.com/studio#command-line-tools-only> and unpack it, so that `sdkmanager` lies in
   `~/Android/Sdk/cmdline-tools/latest/bin`:

   ```bash
   mkdir -p ~/Android/Sdk/cmdline-tools
   unzip commandlinetools-linux-*_latest.zip -d ~/Android/Sdk/cmdline-tools
   mv ~/Android/Sdk/cmdline-tools/cmdline-tools ~/Android/Sdk/cmdline-tools/latest
   ```

3. The SDK's packages: adb in `platform-tools`, the platform `android-36` against which the app's Java classes compile,
   the build tools 36.x (`aapt2`, `d8`, `zipalign`, `apksigner`; `build_apk.sh` takes the newest 36.x it finds) and the
   NDK 30.0.16248370. `sdkmanager` asks first
   that its licences be accepted, which `--licenses` shows one by one:

   ```bash
   ~/Android/Sdk/cmdline-tools/latest/bin/sdkmanager --sdk_root="$HOME/Android/Sdk" --licenses
   ~/Android/Sdk/cmdline-tools/latest/bin/sdkmanager --sdk_root="$HOME/Android/Sdk" \
       "platform-tools" "platforms;android-36" "build-tools;36.0.0" "ndk;30.0.16248370"
   ```

   The scripts find the SDK in `$ANDROID_HOME`, by default `~/Android/Sdk`, and the NDK in `$ANDROID_NDK_HOME`, else
   the newest under the SDK's `ndk` folder. A shell that ssh starts for one command reads no `~/.bashrc`, so an SDK
   elsewhere has to be named in the command itself.

4. The debug key, which signs the APKs of trials. `build_apk.sh` makes it at its first run where
   `~/.android/debug.keystore` is missing, as Android's own tools do; made by hand, it is the same command. It is made
   as Android's own debug key is, with the alias `androiddebugkey`, the password `android` for the store and the key,
   and the name "CN=Android Debug,O=Android,C=US":

   ```bash
   mkdir -p ~/.android
   keytool -genkeypair -keystore ~/.android/debug.keystore -storepass android -alias androiddebugkey \
       -keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Android Debug,O=Android,C=US'
   ```

   `build_apk.sh` signs with `~/.android/debug.keystore`, or with the keystore that `--keystore` names. The key's
   password is Android's well-known one, so the key serves trials only, never an APK passed on to
   others. It stays outside the repository. Keep it: Android installs an APK over the app only when both are signed
   with the same key, and an APK signed with another key needs `adb uninstall org.soundcardlab` first, which deletes
   the app's files, its settings and recordings among them.

### Building the programs and the APK

1. HDF5 for the phone, once, into `~/soundcard-deps/install-android`: the static HDF5 1.14.6 of the computers' builds,
   cross-built for arm64-v8a with its deflate filter on Android's own zlib, which every phone has, so that no zlib is
   built or shipped (Section 159.43 of the plan). The script downloads HDF5's archive and checks its checksum; it runs
   again only to rebuild HDF5:

   ```bash
   packaging/build_deps_android.sh
   ```

2. The programs, the libraries and the APK, in one command:

   ```bash
   sh android/build_apk.sh --build --debuggable
   ```

   or in two, the programs and the libraries first (with the check programs, which `--build` leaves out):

   ```bash
   ./build_android.sh --checks
   sh android/build_apk.sh --debuggable
   ```

   A release, the APK for others, is built the same way with `--release` in place of `--debuggable`:

   ```bash
   sh android/build_apk.sh --build --release
   ```

   `build_android.sh` configures and builds `engine/` and `gateway/` with their presets `android-arm64-release`, into
   `~/soundcard-engine-build/android-arm64-release` and `~/soundcard-gateway-build/android-arm64-release`. `--checks`
   also builds the engine's diagnostics and the gateway's check programs for runs from adb's shell, and `--fresh`
   configures both folders afresh; a folder whose project's `CMakePresets.json` is newer than its cache is configured
   afresh by itself, so that an option taken out of a preset does not keep its old value. The script ends with the
   libraries that each output needs from the phone, which should all be the phone's own system libraries or the two
   that the APK carries (`libscmfft.so`, `libc++_shared.so`), the number
   of compiler warnings, which should be 0, and the source stamp of the tree it built, which it writes beside the
   libraries (`packaging/android_source_stamp.sh`). Without HDF5 from step 1 it stops and names that step. PFFFT, the
   transform of the Android build, is in the source tree (`engine/third_party/pffft`).

   `build_apk.sh` makes `~/soundcard-app-build/soundcardlab.apk`. It stops unless the libraries' source stamp is its
   own tree's, so that an APK never mixes the libraries of one tree with the pages and the Java classes of another,
   and it checks each tool it needs first (`javac`, `keytool`, `zip`, `unzip`, `cmake`), naming the package to
   install. `--build-root DIR`, given to either script, puts the build folders and the APK under `DIR` in place of
   `~`, so that two builds on one computer keep apart; the debug key and HDF5 stay where they are.

   It compiles the Java classes (`javac`, `d8`), puts the manifest and the pages of `frontend/web` together with the
   licences (`packaging/web_licenses.cmake`, the copies that the Settings dialog links), without Steinberg's ASIO
   Compatible logo, which belongs to builds with ASIO, as the computers' packages leave it out without ASIO; it builds
   the JNI bridge with the NDK's clang, adds the libraries of step 2 (the three programs' and the FFT library), links
   the C++ runtime they share from the NDK's own with only what they use (`android/trim_cxx_runtime.sh`), checks that
   every library finds every symbol it needs, strips them, and aligns and signs the APK.
   `--debuggable` marks the APK debuggable, so that `adb shell run-as org.soundcardlab` may read the app's own files,
   its logs and recordings, during trials. `--release` builds the APK for others: never debuggable, its libraries
   stripped of their debug information and symbol tables (`llvm-strip --strip-all`), and signed with the same key and
   application id as the trial builds, the user's choice until another key is chosen (Section 159.53 of the plan). A
   trial build strips the debug information only, which keeps the function names in Android's crash reports. Either
   way the libraries as built go beside the APK, into `soundcardlab.symbols/`, so that a crash's addresses can be named
   afterwards (`ndk-stack`, `llvm-symbolizer`). The version code, by which Android orders two builds and installs an
   update only over a lower one, is the build number, the number of commits of the tree's history (`git rev-list
   --count HEAD`) for every build; `--version-code` or the environment's `SCM_BUILD_NUMBER` gives another, and a tree
   that is no repository needs one of them for a release. The app's version name is the build's version as the
   packages name it, `1920+6b832661` (`.dirty` for changes to the program's sources), the commit taken from
   `SCM_COMMIT` where the tree is no repository, or the source stamp where neither is known; `--version-name` gives
   another. The pair goes on to `build_android.sh`, so that the gateway inside names the same build on the pages.
   `--app-id` gives another application id than `org.soundcardlab`, `--keystore` another key, and `--out` another path
   for the APK.

### Installing the APK and running from adb's shell

adb comes with the SDK's `platform-tools`, on the build computer or on any other computer that reaches the phone. A
phone is reached by USB, or over Wi-Fi once its developer options have Wireless debugging on: `adb pair` once, with
the pairing code and port that the phone shows, then `adb connect` with the address and port that it shows. The APK
goes onto the phone, over an earlier one signed with the same key, with:

```bash
adb install -r ~/soundcard-app-build/soundcardlab.apk
```

Android installs an APK only over one with the same or a lower version code. A build from a tree that is no
repository, such as an export copied to the build computer, takes version code 1 unless `--version-code` gives the
count of the commits it came from (`git rev-list --count HEAD` where the repository is), so give it there. An APK with
a lower code than the installed one fails with `INSTALL_FAILED_VERSION_DOWNGRADE`: `adb install -r -d` lets a build
made with `--debuggable` replace it, and otherwise the app has to be uninstalled first, its data with it.

The programs and the check programs of step 2 run without the app from a folder of their own, `/data/local/tmp/scm`,
which `adb push` fills, together with the two shared libraries that the programs load: `libscmfft.so` from the
engine's build folder, and the NDK's own `libc++_shared.so`, whole
(`toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android/` in the NDK), since the APK's is
trimmed to what the app's libraries use (Section 178.10). From there
`adb shell -n "cd /data/local/tmp/scm && LD_LIBRARY_PATH=. ./<program> ..."` runs a program; `-n` keeps adb from
reading a script's standard input. Every command names only the app's own package, its processes and that folder.
The app's log is read for its own processes only, by their exact names, for example the engine's (`run-as` needs an
APK built with `--debuggable`):

```bash
pid=$(adb shell -n "run-as org.soundcardlab pidof org.soundcardlab:engine")
adb logcat -d --pid="$pid"
```

### What is not automatic yet

The audit of Section 159.44 of the plan found six limits of the pipeline, which Section 159.45 removed; Section 159.53
gave the APK a version code. What is left:

- HDF5 for the phone lies under `~/soundcard-deps/install-android` whatever the build root; another build root uses the
  same HDF5.

## A build with LLVM

On Linux the programs, their checks and the package also build with LLVM's compiler, clang, and its linker, lld,
instead of GCC, which stays the default. A second compiler warns of other things than the first, clang offers
sanitizers that GCC lacks, and its code can be compared with GCC's. On x86-64 that comparison should show little, since
the hot loops with explicit vector instructions and FFTW's own vector kernels do not depend on the compiler. On ARM it
may matter more: the loops written plainly are what the compiler makes of them there, while FFTW's transforms run its
own NEON code for doubles, which `packaging/build_deps_linux.sh` builds in on AArch64 through
`packaging/fftw_neon.cmake` (FFTW's CMake build has no option for it otherwise).

**What it needs.** Besides what the GCC build needs, LLVM's compiler, linker, runtimes and tools; on Ubuntu 24.04
(clang 18), about 200 MiB:

```bash
sudo apt install --no-install-recommends clang lld libclang-rt-18-dev llvm-18
```

`libclang-rt-18-dev` holds compiler-rt, the runtimes of clang's sanitizers and of profile-guided optimisation;
`llvm-18` the tools such as `llvm-symbolizer`, which names the lines in a sanitizer's report, and `llvm-profdata`. The
build keeps GCC's C++ library, libstdc++, which clang uses by default on Linux, so that the package links it statically
as before; LLVM's own libc++ is not needed.

**In one command.** `packaging/build_llvm_linux.sh` runs the whole chain from the libraries to a checked package:

1. the static libraries (zlib, HDF5, FFTW, zlib-ng) built with clang, when any is missing
   (`packaging/build_deps_linux.sh --compiler clang`, into `~/soundcard-deps/install-clang`);
2. the engine and the gateway with every check that needs no sound card
   (`./build.sh --compiler clang --run-checks`, into the `linux-clang-release` build folders);
3. the package (`packaging/build_package_linux.sh --compiler clang`), which writes
   `soundcardlab-<version>-linux-x86_64-clang.tar.gz` into `~/soundcard-package-build/linux-clang`;
4. the package's check (`packaging/package_check_linux.py`), which starts the program on the shared audio device and
   needs no other copy running.

It reuses what an earlier run built: the libraries, the build folders and the downloaded sources stay, and nothing is
removed by the scripts; to start over, remove the folders whose names end in `-clang` by hand. Each step writes a log
into `~/soundcard-llvm-logs/<date and time>` (`--logs DIR` names another folder), the script stops at the first step
that fails and names its log, and otherwise ends with a summary: the sources' commit, the compiler, the warnings, the
package with its SHA-256, the check. `--fresh` configures the build folders of steps 2 and 3 afresh, and
`--no-package-check` leaves step 4 out, for a computer without an audio device or with the program running.

**The pieces.** Each step also runs on its own:

- `packaging/build_deps_linux.sh --compiler clang` builds the libraries with clang into
  `~/soundcard-deps/install-clang`, in build folders of their own (`~/soundcard-deps/build-clang`), from the same
  downloaded sources as GCC's.
- `./build.sh --compiler clang` builds with the presets `linux-clang-release` of the engine and the gateway (`clang`,
  `clang++` and `-fuse-ld=lld`) into `~/soundcard-engine-build/linux-clang-release` and
  `~/soundcard-gateway-build/linux-clang-release`, beside GCC's `linux-release`, and takes its libraries from
  `SOUNDCARD_DEPS_CLANG`, else `~/soundcard-deps/install-clang`; `./start.sh --preset linux-clang-release` starts that
  build.
- `packaging/build_package_linux.sh --compiler clang` builds the package with the root preset `package-linux-clang`;
  its archive's name ends in `-clang` (the cache variable `SCM_PACKAGE_SUFFIX`), so that it can lie beside GCC's.

**What a run gives.** On the Linux test computer (Ubuntu 24.04, x86-64, clang and lld 18.1.3) the whole chain took 11
minutes, the libraries built with clang included: no compiler warning in the full build or the package's, every engine
diagnostic, gateway check program and page check passed, and so did the package's check. The first build with clang
had warned of 14 things in the checks, the diagnostics and the gateway that GCC's `-Wall -Wextra` does not; they were
fixed, and a build with warnings is new again.

**Floating point.** Where fused multiply-add is enabled (the AVX2 and FMA copies on x86-64, and every ARM processor),
clang fuses a multiplication and an addition only within one expression, GCC across statements as well, so the last bits
of some results can differ between the two builds. The files where that would matter are built with
`-ffp-contract=off` by both (`engine/CMakeLists.txt`), and the checks compare with tolerances.

## Checks that need no sound card

These run on a computer without any audio device, so a build server can run them on every commit. Each check program
prints one line per check (`ok` or `FAIL`, the value, the reference, the error and the tolerance) and exits with 1 if
any check failed.

**The engine's diagnostics.** Build them with the target `diagnostics`, then run each; on Windows from the engine's
folder:

```powershell
cmake --build --preset msvc-release --target diagnostics
```

and run `core_checks`, `command_checks`, `dsp_checks`, `fft_checks`, `meters_checks`, `pass_checks`, `zoom_checks`,
`asio_core_checks`, `platform_checks` and `input_controls_checks` from the build folder (on Linux the same names, built with `--preset
linux-release`; there `input_controls_checks` also runs outside tools that fail in each way). `layout_dump`, built with
them, is compared with the Python check library's layout by `python frontend/checks/layout_check.py <path of
layout_dump>`. `zoom_checks --dump DIR` also writes the zoom spectrum's decimation chain stage by stage, which `python
engine/diagnostics/zoom_reference_check.py DIR` compares with SciPy's `upfirdn`. The diagnostics
`device_lister`, `fft_demo`, `loopback_probe` and `sysfx_tool` (Windows only) open audio devices and are not part of
this set.

**The gateway's check programs.** The gateway's build makes one program per file in `gateway/checks`
(`calibration_check`, `files_check`, `gen_check`, `input_controls_check`, `recorder_check` and the others); run every
`*_check` program in the gateway's build folder. They find their reference data through the source folder compiled
into them, so they run from any folder, and none starts the engine.

**The page checks.** With Node.js, from the repository's root, run each `frontend/checks/*_check.js`, for example
`node frontend/checks/page_logic_check.js`. They load the pages' scripts against stand-in elements and a stand-in
gateway.

**The Python checks without the engine.** From the repository's root: `frontend/checks/calibration_check.py`,
`delta_check.py`, `impedance_check.py`, `input_filter_design_check.py` and `processing_checks.py` compute against the
check library (`frontend/scm_client`). `generator_render_check.py` and `passthrough_render_check.py` render the
generator page in a headless browser against a stand-in gateway and need Edge or Chrome (`SCM_BROWSER` names another);
`zoom_render_check.py` serves the pages itself with made-up results and data and drags zoom rectangles over their
plots in the same headless browser.

## Checks that need a sound card

The live checks start the engine and the gateway and play and record through the sound card; `frontend/README.md`,
"Checks", describes each. `python gateway/tools/live_suite.py --dbfs -16 --log live.txt` runs them one after another,
each with its own engine. They find the programs in the preset build folders, or where `SCM_ENGINE_BIN` and
`SCM_GATEWAY_BIN` say. Only one engine may run at a time: stop any other first. The render checks that start the engine
(`page_render_check.py`, `pages_header_check.py`, `meters_page_render_check.py`, `usability_interactions_check.py` and
others) and the package checks above belong here too.

**The end-to-end checks need a pass-through from the output to the input.** Most of them play a tone on the output and
look for it on the input, so what the sound card plays must come back to it:

- Connect output 1 to input 1 with a cable, split with a Y-cable to input 2 as well: `loopback_page_check.py` reads both
  inputs. The Linux test set-up has a Topping E2x2 whose line output 1 is split to its inputs 1 and 2; its suite
  (`notes/framework/scripts_archive/linux_port/e2e_suite_linux.sh`) switches PipeWire's default output and input to the
  interface for the run.
- The loop's gain at 1 kHz must be at least -40 dB (`loopback_page_check.py --min-loop-gain`), without clipping the
  inputs. Through the shared device the tone must reach the inputs above 1e-4 FS rms for `retune_live_check.py`.
- The checks written for a laptop (`fra_live_check.py`, `fra_periodic_live_check.py`, `histogram_live_check.py`,
  `meters_live_check.py`, `tone_bin_lock_check.py` and `passthrough_live_check.py`) work through the cable, and also
  through the air from a laptop's speakers to its microphone in a quiet room.
- A few need no pass-through: `device_loss_live_check.py`, `duplex_live_check.py`, `files_live_check.py` and
  `page_render_check.py --silent`. `event_console_live_check.py` and `genmod_live_check.py` use the E2x2's digital loop,
  its USB output channels 3 to 6 returned as inputs 3 to 6, and `genmod_live_check.py` also uses the analog cable.
- Without the pass-through the checks that look for the tone fail. That is the missing loop, not a fault of the program.

## A build with debug symbols, and heaptrack to look for memory leaks

The packages' programs are stripped and the release builds carry no debug information, so a memory profiler run on
them names addresses instead of functions. To find where a program's memory goes, build it with symbols and run it
under heaptrack, which records every allocation and free with its call stack and reports what was still held when the
program ended. heaptrack runs on Linux.

**A build with symbols.** `build.sh` with its release preset gives the packages' optimisation; `-g` in `CFLAGS` and
`CXXFLAGS` adds the debug information, which CMake takes at a build folder's first configure. Pointing `HOME` at a
folder of its own for the build gives it its own preset build folders, so the usual builds stay as they are; the
dependency folder is then named with `--deps`, from the real home folder. From the repository's root:

```bash
S=$HOME/soundcard-symbols            # the symbol build's own folder
mkdir -p "$S"
HOME="$S" CFLAGS=-g CXXFLAGS=-g ./build.sh --deps "$HOME/soundcard-deps/install"
file "$S/soundcard-gateway-build/linux-release/gateway"     # says "with debug_info, not stripped"
```

The programs land in `$S/soundcard-engine-build/linux-release` and `$S/soundcard-gateway-build/linux-release`. A
folder already configured without `-g` keeps its flags; `--fresh` configures it again.

**heaptrack.** On Ubuntu and Debian, `sudo apt install heaptrack` (Ubuntu 24.04 has 1.5.0; `heaptrack_print` comes
with it, and `heaptrack-gui`, a separate package, draws the memory over time and flame graphs).

**Running under it.** Start the programs as the launcher starts them: the engine first, then the gateway under
heaptrack, each in a terminal of its own (or detached with `setsid nohup ... &`). Only one engine may run, so stop any
other copy of the program first.

```bash
"$S/soundcard-engine-build/linux-release/engine"
heaptrack -o "$HOME/heaptrack-gateway" "$S/soundcard-gateway-build/linux-release/gateway" --port 8765 --host 0.0.0.0
```

The development build finds the pages in the source tree by itself (`--web DIR` names another folder). Use the pages as
usual for as long as the run should last; a leak in a path that runs on an action (opening and closing pages, starting
and stopping the analysis, changing the FFT length, opening the 3D waterfall or the zoom window, loading presets or
calibration files, saving CSVs, recording) shows best when that action is repeated many times. Stop with Shut down in
the page's Settings, or Ctrl+C in the gateway's terminal and then the engine's: heaptrack completes its file,
`~/heaptrack-gateway.zst` (`.gz` where zstd is not installed; a `%p` in the name given to `-o` adds a number that
keeps runs apart), only when the gateway ends normally, not when it is killed. The gateway runs somewhat
slower under heaptrack and holds a little more memory for it, and the file grows with the number of allocations, to
some hundreds of megabytes over hours. The engine can be run under heaptrack the same way, but heaptrack adds work to
every allocation, and an allocation in the audio thread (which should make none once it runs) may then cost a dropout.

**Reading the report.** `heaptrack_print --print-leaks ~/heaptrack-gateway.zst | less` lists the call stacks that
allocated most often, those holding the most memory at the peak, the temporary allocations, and, with
`--print-leaks`, the memory leaked: each stack whose allocations were still held when the program ended, with the
amount. It ends with the totals (the peak heap, the peak resident memory and the memory leaked). Memory freed only at
exit by design, such as caches and FFT plans, shows
among the leaks too: a real leak is one whose amount grows with the length of the run or with the number of times an
action was repeated, so compare two runs that differ in that. `heaptrack_gui` shows the heap over time, where a leak is
a steady rise and a buffer that fills is a rise that levels off.

**Without a profiler.** The resident memory of a running copy can also be followed over hours without a debug build:
`notes/framework/scripts_archive/memory_check/linux_mem_sampler.sh <engine pid> <gateway pid> 8765 <file>` reads `/proc`
once a minute and writes, for both programs, the heap, the shared memory, the private memory, the threads, the open file
descriptors, the memory mappings (with those of the engine's shared-memory segments that are already deleted but still
mapped) and the gateway's connections. A leak is a steady rise in one of them, not the steps of a buffer filling.

## Notes for a build server

- Two workflows do this on GitHub's hosted runners, each started by hand from the repository's Actions page
  (framework_plan.md, Section 184.7). `.github/workflows/packages.yml` builds the Windows zip, the Linux archive and,
  with the signing key in the repository's secret `ANDROID_KEYSTORE_B64`, the Android APK, with the scripts below,
  and publishes them as a release when given a tag; `.github/workflows/checks.yml` runs `build.ps1 -RunChecks` and
  `./build.sh --run-checks`. Hosted build computers have no audio device, so the live checks and the package checks
  stay manual.
- On Windows the build steps need Visual Studio's compiler environment (`vcvars64.bat`, or a step that sets it up);
  CMake and Ninja come with Visual Studio. `build.ps1` sets it up itself, so a workflow step can be
  `.\build.ps1 -RunChecks` on Windows and `./build.sh --run-checks` on Linux; each exits with 1 on a failed build or
  check, and its `build-info.txt` in each build folder can be kept with the build's log.
- The dependency folders (`soundcard-deps`) depend only on the versions of zlib, HDF5, FFTW and zlib-ng in the
  `build_deps_*` scripts and
  can be cached between runs under a key made from those scripts.
- The Linux package's oldest supported glibc is the build computer's; build on the oldest distribution to be supported.
- The engine, its diagnostics and the gateway build without a warning (`build.ps1 -Fresh -Checks` and
  `./build.sh --fresh --checks` print the count, 0), with MSVC at `/W4` (Visual Studio 18) and with gcc
  13 at `-Wall -Wextra` (Ubuntu 24.04), so a warning in a build log is new and worth a look. The check programs leave
  out gcc's `-Wmissing-field-initializers`: they fill commands and settings as aggregates that name their first fields
  only, the rest zero by design.
