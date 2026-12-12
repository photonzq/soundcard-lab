"""Plan Section 38: a package to redistribute (the portable folder, the launcher and its three designs as Figures 102
to 104, the runtimes and HDF5, the paths of the build computer kept out, the licences, the checks, what is open).

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

SECTION = r"""## 38. A package to redistribute

The program has so far been built and started from its source tree: the engine and the gateway from their own build
folders, and `start.ps1` to start them. Someone who only wants to use it should be able to download one archive,
unpack it anywhere and start it, with nothing to build and nothing else to install. This section describes that
package for Windows and Linux: what it holds, how a small launcher starts and stops the two programs, what had to
change so that the programs run outside the source tree, what keeps every path and name of the build computer out of
them, and how the package is checked. The work is on the branch `packaging`; the decisions were the user's: a native
launcher that passes the programs' messages and every way of stopping on to both of them, and HDF5 linked in
statically.

### 38.1 What the package holds

The package is one folder, packed as a zip archive on Windows and a gzipped tar archive on Linux, named
`soundcard-<version>-<system>`. The version is the project's (0.1.0) followed by the commit it was built from, as
`git describe` gives it, so that a report can be traced to its source. Table 78 lists the folder.

*Table 78. The package's folder, with the sizes of the build of the commit 45992cb (Windows: MSVC 14.52; Linux: GCC
13.3 on Ubuntu 24.04, stripped).*

| Path | What it is | Windows | Linux |
|---|---|---|---|
| `soundcard` (`.exe`) | The launcher (Section 38.2) | 0.21 MB | 0.23 MB |
| `bin/engine` | The engine | 0.78 MB | 1.09 MB |
| `bin/gateway` | The gateway, with HDF5 and zlib linked in | 5.44 MB | 8.39 MB |
| `bin/recorder` | The recorder, which the gateway starts | 0.64 MB | 2.02 MB |
| `web/` | The pages, their fonts and icons (`frontend/web`) | 1.4 MB | 1.4 MB |
| `licenses/` | The licences (Section 38.4) | | |
| `README.txt`, `VERSION` | How to start and stop it, where data goes; the version | | |
| The archive | | 3.6 MB | 5.5 MB |

The root `CMakeLists.txt` builds the engine, the gateway and the launcher as one project and installs this folder;
CMake's packager (CPack) packs it. The engine and the gateway keep their own builds for development, unchanged.

### 38.2 Starting and stopping

The engine and the gateway are two processes on purpose (Section 36.4), so a package needs something that starts both,
opens the page, and stops both together. Three designs were weighed. The chosen design (Figure 102) is a small
launcher program, `soundcard`, that does what `start.ps1` does. The limited design (Figure 103) keeps scripts only: a
command file calling `start.ps1` on Windows and a shell script on Linux; it needs no new code, but PowerShell's
execution policy can refuse the script on a managed computer, and a script cannot pass the console's events on as
reliably. The rejected design (Figure 104) lets the gateway start the engine as its child; it gives one program to
run, but couples the two processes that the design keeps apart, so that the gateway's failure would stop the
measurement.

![Figure 102](figures/framework_package_launcher.png)

*Figure 102. The chosen design: the launcher starts the engine and the gateway in its console, opens the page, and
stops both together. Drawing: `scripts_archive/fig_package.py`.*

![Figure 103](figures/framework_package_scripts.png)

*Figure 103. The limited design: start scripts only. Drawing: `scripts_archive/fig_package.py`.*

![Figure 104](figures/framework_package_gateway.png)

*Figure 104. The rejected design: the gateway starts the engine as its child. Drawing:
`scripts_archive/fig_package.py`.*

**The launcher** (`launcher/launcher.cpp`) finds the engine and the gateway in `bin/` beside it, starts the engine
(unless one already runs, which it finds through the engine's own directory mapping and then uses and leaves running,
as `start.ps1` does), starts the gateway with the pages in `web/`, waits until the page answers and opens it in the
default browser. Its options are those of `start.ps1`: `--port`, `--host`, `--shared`, `--no-browser`, and
`--engine-arg` for any option of the engine. The user asked for two things, and the launcher is built around them.

1. **The programs' messages are passed on.** The engine and the gateway write to the launcher's own console or
   terminal: they are started with its standard handles, so their lines show as when each is started by hand, and a
   redirection of the launcher's output takes theirs as well.
2. **Every way of stopping reaches both programs**, and each then stops as on its own Ctrl+C: the engine ramps its
   output down and puts back the audio settings it changed, and the gateway closes its pages. A program still running
   10 s later is ended outright.
   - Windows: the three programs share one console, so Ctrl+C and the closing of the window reach each of them; the
     launcher only waits. When one program ends by itself, the launcher sends Ctrl+C to the console's programs. A job
     object ends both programs outright if the launcher itself is ended without stopping them (from Task Manager), so
     that none is left behind.
   - Linux: the engine and the gateway run in process groups of their own, so that the terminal's signals (Ctrl+C's
     SIGINT, SIGHUP when the terminal closes, SIGQUIT) reach the launcher alone, which sends each program SIGINT,
     the signal both stop on. The kernel sends each SIGTERM if the launcher ends without stopping them.

**Closing a console window on Windows.** Windows ends a process as soon as its console handler returns from the close
event, so until now closing the window of `start.ps1`, or of the engine, ended the engine before it had ramped its
output down and put back the enhancements setting. The engine's and the gateway's handlers (`engine/src/platform_win.cpp`,
`gateway/src/main.cpp`) now wait in that case, and the process ends when the program has stopped by itself (Windows
still ends it after its time-out of about 5 s). Windows gives the close event to the console's programs one after
another, so the gateway may stop before the launcher's turn; the launcher then says that the gateway has stopped and
stops the engine too, which ends the same way.

### 38.3 Runtimes, libraries and the build computer's traces

**The runtimes are linked in.** On Windows the package's programs use the static C and C++ runtime (`/MT`), so that
they need no Visual C++ Redistributable: they depend only on libraries that come with Windows (kernel32, advapi32,
shell32, ole32, avrt and ws2_32, as `dumpbin /dependents` lists them). On Linux the C++ runtime is linked in (`-static-libstdc++
-static-libgcc`), and glibc and ALSA's `libasound.so.2` stay shared, as every distribution has them. A Linux package
then runs on distributions whose glibc is at least that of its build: the build on Ubuntu 24.04 asks for glibc 2.38
(the newest symbol version its programs use), so it does not run on Ubuntu 22.04 (glibc 2.35).

**HDF5 is linked in statically**, as the user decided. Neither system had a static HDF5 built with the package's
runtime, so `packaging/build_deps_windows.cmd` and `packaging/build_deps_linux.sh` build zlib 1.3.1 and HDF5 1.14.6
from their source releases (checked against their SHA-256 sums), as static libraries with only what the gateway uses:
HDF5's C library and its deflate filter, without the high-level, C++, Fortran and Java libraries, the tools, the tests
and the examples. On Windows they use the static runtime; on Linux they are position-independent, so that they link
into the distribution's position-independent programs.

**No path or name of the build computer goes into the programs.** A package carries its programs to other people,
and a path compiled into them, such as the build folder under the builder's user folder, gives away the builder's
user name and folders. Four sources of such text were found and closed.

1. The gateway took the source tree's `frontend/web` as its default folder for the pages. It now looks for `web/`
   beside its executable and one folder up (the package's `bin/gateway` beside `web/`), and compiles in the source
   tree's folder only in a developer's build (`GATEWAY_SOURCE_WEB`, off in a package).
2. HDF5 names its source files in its error messages (`__FILE__`). The dependency scripts trim these to paths relative
   to the source tree (MSVC's `/d1trimfile`, GCC's `-ffile-prefix-map`).
3. HDF5 compiles its build settings into the library (`H5build_settings.c`): the installation folder, the build
   folder, the compiler flags, and on Linux the host's name. The scripts leave out HDF5's embedded library information
   and scrub this file after configuring and before compiling (`packaging/scrub_build_settings.cmake`): the folders
   become `<deps>`, and the user and host fields are emptied.
4. The check programs, which are not part of the package, keep the source tree's folder for the pages.

Before the third step the Windows gateway held 53 strings with the builder's user folder and the Linux gateway 20;
after it, a search of every file in both unpacked archives for the build folders, the user's name and the computer's
name finds none.

### 38.4 Licences

The package's `licenses/` folder holds the licence of every component the programs contain, with an index
(`licenses/README.txt`): CivetWeb and yyjson (MIT), pocketfft (3-clause BSD), the code ported from SciPy and NumPy
(3-clause BSD: the filter designs, the bounded least-squares fit and other numerical routines), the Selawik font (SIL
Open Font License 1.1, the release's unmodified files) and the icon font (MIT), HDF5 (its BSD-style licence, in two
files) and zlib. The static Microsoft runtime and GCC's runtime under its Runtime Library Exception ask for no notice.

The program has no licence of its own yet: the repository holds no `LICENSE` file. Until it has one, nobody may
redistribute it, and the build says so with a warning. Choosing it is the user's decision; once a `LICENSE` file is at
the repository's root, the build puts it into the package as `licenses/soundcard-LICENSE.txt`. The ASIO build of the
engine stays off in a package: with the Steinberg SDK under its GPLv3 option it would put the package under GPLv3.

### 38.5 Building a package

On Windows, with Visual Studio's C++ tools, CMake and Ninja, `packaging\build_deps_windows.cmd` once (zlib and HDF5
into `%USERPROFILE%\soundcard-deps`), then `packaging\build_package_windows.cmd`, which builds with the root preset
`package-windows` into `%USERPROFILE%\soundcard-package-build\windows` and writes the zip there. On Linux, with a C++
compiler, CMake, Ninja, pkg-config and ALSA's headers, `packaging/build_deps_linux.sh` once, then
`packaging/build_package_linux.sh` (preset `package-linux`, into `~/soundcard-package-build/linux`). The new build and
dependency folders are in the user's folder, not in `%LOCALAPPDATA%`, where folders a program of this desktop app
creates are visible to that app alone.

### 38.6 How the package is checked

`packaging/package_check_windows.py` and `packaging/package_check_linux.py` take an archive, unpack it into a folder
whose path holds spaces and letters beyond ASCII (`Paket prüfung ü`), check its layout, its licences, the version the
launcher reports and, on Linux, that the programs need no C++ runtime, HDF5 or zlib of the system. Then they start the
launcher three times, each time with the engine in shared mode and the page on its own port, check that the page
answers with the package's `index.html` and that one engine and one gateway run from the package's `bin/`, and stop it
in one of three ways: by Ctrl+C (on Linux SIGINT to the launcher's process group, as a terminal sends it), by closing
the console window (on Linux SIGHUP, as a closing terminal sends it), and by ending the gateway outright. Each way must
end the launcher within 20 s, leave no program of the package running, and let the engine stop as on its own Ctrl+C
(it prints `stopped`) and, but for the third way, the gateway too (it logs `gateway stopped`).

Both checks pass on both systems except for the program's own licence (Section 38.4). On Windows the three ways took
3.5 to 5.9 s from the start of the launcher to its end; on Linux 1.2 to 2.2 s. The check of the Linux archive after
the scrub of step 3 above was not repeated, because another session's engine was running on the test machine; the
change since the passing run touches only the text that HDF5 compiles in. All 17 check programs of the gateway pass
on the package build, with its static runtime and static HDF5.

### 38.7 What remains

1. **The program's own licence**: the user's choice (Section 38.4).
2. **Builds in CI.** A workflow on GitHub can build both archives on every tagged commit, run the check programs
   (the live checks need a sound card and stay a manual step) and attach the archives to a release. A Linux build in
   an older distribution (Ubuntu 22.04, glibc 2.35) would widen the systems the package runs on.
3. **Code signing on Windows.** Unsigned programs from the internet meet SmartScreen's warning on their first start;
   the README says how to pass it. An Authenticode signature removes it.
4. **Installers.** A `.deb` package from the same install rules, an installer for Windows, and an arm64 build for
   small boards, as the user needs them.
5. **The names.** The launcher and the archives are called `soundcard`; the product's name is the user's to choose,
   and a few lines of the root `CMakeLists.txt` and `launcher/CMakeLists.txt` change it.

"""

anchor = "\n## References\n"
if s.count(anchor) != 1:
    sys.exit("expected one References heading")
s = s.replace(anchor, "\n" + SECTION + "## References\n")
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: Section 38 added")
