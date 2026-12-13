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

**Linux** (any mainstream 64-bit distribution): a C++20 compiler (gcc 10 or Clang 10 and newer), CMake 3.25 or newer,
Ninja, git, pkg-config, and the development files of ALSA, D-Bus and HDF5; "A fresh Linux machine, step by step" below
gives the whole sequence. `engine/README.md`, "Setting up a Linux machine", step 1,
gives the one install command for Ubuntu and Debian, Fedora, Arch and openSUSE; steps 2 to 5 set up real-time
priority, build folders on a larger drive, a headset microphone the BIOS leaves undeclared, and a math font, none of
which a build needs. The checks need the same Node.js and Python packages, and Google Chrome or Chromium for the
render checks.

## A fresh Linux machine, step by step

These steps take a fresh Ubuntu or Debian machine to a running program; Fedora, Arch and openSUSE differ only in the
package names of step 1, which `engine/README.md`, "Setting up a Linux machine", step 1, gives.

1. The build tools and libraries:

   ```bash
   sudo apt update
   sudo apt install -y build-essential cmake ninja-build git pkg-config libasound2-dev libdbus-1-dev libhdf5-dev
   ```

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

Steps 3 to 6 of the engine README's machine set-up are optional: build folders on a larger drive, a headset microphone
the BIOS leaves undeclared, a math font for the formulas, and Wi-Fi power saving.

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
(`./start.sh --help` lists its options: `--shared`, `--port`, `--local-only`, `--host`, `--no-browser`, `--preset`,
`--engine-arg`). Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux" and "The
gateway on Linux"). The page is `http://127.0.0.1:8765/` on the computer itself.

The gateway listens on every network interface and prints at start the addresses where the page is opened, so another
computer or a phone opens it at `http://<this computer's address>:8765/`. It asks for no password: every device on those
networks can open the pages and control the instrument. On a network you do not trust, start with `--local-only`
(`start.ps1 -LocalOnly`), which keeps the gateway on 127.0.0.1, and reach it from another computer through an SSH
tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/` there). On Windows the
firewall asks once whether to let a newly built gateway through; on Linux a firewall such as ufw may need the port
opened. The pages take the fonts of the computer whose browser shows them: on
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
generator page in a headless browser against a stand-in gateway and need Edge or Chrome (`SCM_BROWSER` names another);
`zoom_render_check.py` serves the pages of results itself with made-up results and drags zoom rectangles over their
plots in the same headless browser.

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
- The engine, its diagnostics and the gateway build without a warning, with MSVC at `/W4` (Visual Studio 18) and with gcc
  13 at `-Wall -Wextra` (Ubuntu 24.04), so a warning in a build log is new and worth a look. The check programs leave
  out gcc's `-Wmissing-field-initializers`: they fill commands and settings as aggregates that name their first fields
  only, the rest zero by design.
