# Sound-card measurement program

Notes and prototypes for a measurement program that uses a PC audio interface as the digitiser: spectrum analysis,
filtering, lock-in and frequency-response measurements, and pulse-height analysis for gamma and X-ray spectroscopy.

## Layout

| Folder | Content |
|---|---|
| `notes/` | The survey and design note `Soundcard_measurement_apps_survey.md`, with its figures, the scripts behind every figure and number (`scripts_archive/`, indexed in its README) and the research records. Downloaded sources (`notes/sources/`) are kept locally and are not part of the repository. |
| `notes/framework/` | The framework plan for the first version, `framework_plan.md`, with its figures, scripts (`scripts_archive/`, indexed in its README) and the records of the first build's tests. Its downloaded sources (`notes/framework/sources/`) are kept locally as well. |
| `engine/` | The native engine prototype in C++ (see `engine/README.md`). |
| `gateway/` | The gateway, a compiled program between the engine and the pages, and its recorder (see `gateway/README.md`). |
| `launcher/` | The launcher of a package, `soundcardlab`, which starts the engine and the gateway and stops them together. |
| `packaging/` | The scripts that build a package and its static libraries, the package's README and its checks. |
| `licenses/` | The licences of the components the programs contain, copied into a package. |
| `frontend/` | The pages (`web/`), their checks and the live checks, and the Python check library (see `frontend/README.md`). |

## Building, checking and starting

`BUILDING.md` builds the program from a clean computer on Windows and on Linux (on Linux, "A fresh Linux machine, step
by step" goes from the packages to install to a running program; `build.ps1` and `build.sh` at the root build the
programs in one command, the checks only on request), starts a development build, builds the packages, and lists the checks that need no sound card, which a build server can run, apart from the live checks. The
parts' own READMEs go further: `engine/README.md` (the engine, setting up a Linux machine, running it),
`gateway/README.md` (the gateway's options, structure and checks) and `frontend/README.md` (the pages, `start.ps1` and
every check). A package carries its own README (`packaging/README-windows.txt`, `packaging/README-linux.txt`), which
tells its user how to start it, stop it and open the page from another device.

## A package to redistribute

`packaging/` builds a folder that runs wherever it is unpacked, with nothing else to install: the engine, the gateway
and its recorder in `bin/`, the pages in `web/`, the licences in `licenses/`, and a small launcher, `soundcardlab`, that
starts both programs, opens the page and stops both together. On Windows run `packaging\build_deps_windows.cmd` once
(static HDF5 and zlib), then `packaging\build_package_windows.cmd`; on Linux `packaging/build_deps_linux.sh` and
`packaging/build_package_linux.sh`. `packaging/package_check_windows.py` and `package_check_linux.py` check an
archive. The program is under the MIT licence (`LICENSE`). The design and what remains open are in
`notes/framework/framework_plan.md`, Section 38.
