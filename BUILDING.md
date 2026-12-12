# Building and checking

This guide builds the program from a clean computer, on Windows and on Linux, and runs its checks. It separates the
checks that need no sound card, which a build server can run on every commit, from the live checks, which need a sound
card and stay a manual step. The program has three compiled parts: the engine (`engine/`), the gateway and its recorder
(`gateway/`), and, for a package, the launcher `soundcardlab` (`launcher/`). The pages (`frontend/web`) are served as
they are.

## Tools

**Windows** (10 or 11, 64-bit):

- Visual Studio 2022 or newer with the "Desktop development with C++" workload, which brings the compiler, CMake and
  Ninja. Every build command below runs in a "Developer PowerShell for VS" window, or in any shell after Visual
  Studio's `vcvars64.bat` has set up the compiler's environment.
- For the checks: Node.js (a current long-term release) for the page checks, and Python 3 with NumPy, SciPy, aiohttp
  and psutil for the Python checks; the render checks also need Microsoft Edge or Google Chrome.

**Linux** (any mainstream 64-bit distribution): a C++20 compiler (gcc 10 or Clang 10 and newer), CMake, Ninja, git,
pkg-config, and the development files of ALSA, D-Bus and HDF5. `engine/README.md`, "Setting up a Linux machine", step 1,
gives the one install command for Ubuntu and Debian, Fedora, Arch and openSUSE; steps 2 to 5 set up real-time
priority, build folders on a larger drive, a headset microphone the BIOS leaves undeclared, and a math font, none of
which a build needs. The checks need the same Node.js and Python packages, and Google Chrome or Chromium for the
render checks.

## A development build

The engine and the gateway are separate CMake projects, each with its presets. A development build compiles in the
source tree's `frontend/web` as the gateway's last place to look for the pages, so it runs straight from the build
folders.

**Windows**, from the repository's root:

```powershell
Push-Location engine; cmake --preset msvc-release; cmake --build --preset msvc-release; Pop-Location
Push-Location gateway; cmake --preset msvc-release; cmake --build --preset msvc-release; Pop-Location
```

The programs land in `%LOCALAPPDATA%\soundcard-engine-build\msvc-release` and
`%LOCALAPPDATA%\soundcard-gateway-build\msvc-release`. The presets `msvc-debug` (and, for the engine, `msvc-asan` with
AddressSanitizer) build the same into folders of their own names.

**Linux**, from the repository's root:

```bash
(cd engine && cmake --preset linux-release && cmake --build --preset linux-release)
(cd gateway && cmake --preset linux-release && cmake --build --preset linux-release)
```

The programs land in `~/soundcard-engine-build/linux-release` and `~/soundcard-gateway-build/linux-release`; the
presets `linux-debug` (and `linux-tsan` for the engine) build the same into folders of their own names.

The gateway builds HDF5 exports when CMake finds HDF5's C library and builds without them otherwise
(`gateway/README.md`, "HDF5 exports").

## Starting a development build

On Windows, `start.ps1` at the repository's root starts the engine and the gateway from the release builds, opens the
page and stops both when the gateway ends (`frontend/README.md`, "Building and starting", lists its options). On Linux,
`./start.sh` at the repository's root does the same from the `linux-release` builds: Ctrl+C, closing the terminal, or
either program ending stops both, each as on its own Ctrl+C, and an engine that already runs is used and left running
(`./start.sh --help` lists its options: `--shared`, `--port`, `--host`, `--no-browser`, `--preset`, `--engine-arg`).
Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux" and "The gateway on
Linux"). The page is `http://127.0.0.1:8765/`.

The gateway listens on 127.0.0.1 unless `--host` says otherwise. With `--host 0.0.0.0` every device on the network can
open the pages and control the instrument: the gateway asks for no password. Use it on a trusted network only, or reach
a gateway on 127.0.0.1 from another computer through an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`,
then open `http://127.0.0.1:8765/` there). The pages then take the fonts of the computer whose browser shows them: on
a Linux computer that shows them, a full math font is suggested for the formulas (`engine/README.md`, Linux set-up
step 5; on Ubuntu and Debian `sudo apt install -y fonts-lmodern`), and a Windows computer has one, Cambria Math. Over
Wi-Fi, switch off the wireless card's power saving on the computer that runs the gateway (the package READMEs and `engine/README.md`, Linux set-up step 6, show how): with it on, a quiet page waited up to 300 ms for the card to wake.

## A package to redistribute

A package is a folder that runs wherever it is unpacked (`notes/framework/framework_plan.md`, Section 38): the engine,
the gateway and the recorder in `bin/`, the pages in `web/`, the licences in `licenses/`, and the launcher
`soundcardlab`, which starts both programs, opens the page and stops both together. It links the C and C++ runtimes and
HDF5 statically.

**Windows**, in a developer shell: `packaging\build_deps_windows.cmd` once (it downloads zlib and HDF5, checks their
SHA-256 and builds them statically into `%USERPROFILE%\soundcard-deps`), then `packaging\build_package_windows.cmd`,
which builds with the root preset `package-windows` and writes `soundcardlab-<version>-windows-x64.zip` into
`%USERPROFILE%\soundcard-package-build\windows`.

**Linux**: `packaging/build_deps_linux.sh` once (into `~/soundcard-deps`; it needs wget or curl), then
`packaging/build_package_linux.sh`, which writes `soundcardlab-<version>-linux-<processor>.tar.gz` into
`~/soundcard-package-build/linux`. The package runs on distributions whose glibc is at least as new as the build
computer's, so an older build computer reaches more systems.

The scripts can be run from any folder. `packaging/package_check_windows.py` and `packaging/package_check_linux.py`
take an archive, unpack it into a folder whose path holds spaces and letters beyond ASCII, check its layout, licences
and version, and start and stop the launcher three ways (framework_plan.md, Section 38.6). They start the engine in
shared mode, so they need an audio device.

## Checks that need no sound card

These run on a computer without any audio device, so a build server can run them on every commit. Each check program
prints one line per check (`ok` or `FAIL`, the value, the reference, the error and the tolerance) and exits with 1 if
any check failed.

**The engine's diagnostics.** Build them with the target `diagnostics`, then run each; on Windows from the engine's
folder:

```powershell
cmake --build --preset msvc-release --target diagnostics
```

and run `core_checks`, `command_checks`, `dsp_checks`, `meters_checks`, `pass_checks`, `platform_checks` and
`input_controls_checks` from the build folder (on Linux the same names, built with `--preset linux-release`; there
`input_controls_checks` also runs outside tools that fail in each way). `layout_dump`, built with them, is compared with
the Python check library's layout by `python frontend/checks/layout_check.py <path of layout_dump>`. The diagnostics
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
generator page in a headless browser against a stand-in gateway and need Edge or Chrome (`SCM_BROWSER` names another).

## Checks that need a sound card

The live checks start the engine and the gateway and play and record through the sound card; `frontend/README.md`,
"Checks", describes each. `python gateway/tools/live_suite.py --dbfs -16 --log live.txt` runs them one after another,
each with its own engine. The tone checks need the output to reach the input: a loopback cable, or the speakers and the
microphone of a quiet room at a level the room allows. They find the programs in the preset build folders, or where
`SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` say. Only one engine may run at a time: stop any other first. The render checks
that start the engine (`page_render_check.py`, `pages_header_check.py`, `meters_page_render_check.py`,
`usability_interactions_check.py` and others) and the package checks above belong here too.

## Notes for a build server

- A workflow can build both packages on every tagged commit, run the checks that need no sound card on both systems,
  and attach the two archives to a release (framework_plan.md, Section 38.7). Hosted build computers have no audio
  device, so the live checks and the package checks stay manual.
- On Windows the build steps need Visual Studio's compiler environment (`vcvars64.bat`, or a step that sets it up);
  CMake and Ninja come with Visual Studio.
- The dependency folders (`soundcard-deps`) depend only on the zlib and HDF5 versions in the `build_deps_*` scripts and
  can be cached between runs under a key made from those scripts.
- The Linux package's oldest supported glibc is the build computer's; build on the oldest distribution to be supported.
