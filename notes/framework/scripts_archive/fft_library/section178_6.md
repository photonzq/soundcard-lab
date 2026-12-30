
### 178.6 The FFT layer as one library, and FFTW's plans measured by the launcher, as built

The user asked for Sections 178.4 and 178.5 to be built on a branch, with one change to 178.5's recommendation: FFTW's
plans are measured by the launcher rather than by a mode of the engine, and an engine started without the launcher
estimates the plans its wisdom file lacks, which it already did (Section 98.8). It is built on the branch `fft-library`:
the library and the launcher's measurement in 9d3679e1, the package checks, the scripts and the READMEs in c2a1cb37, the
Linux check's fix, the figure and the scripts in c5c850c9, and this note after them. The user also asked, meanwhile, for
a sentence in the repository's README that the program is meant to be efficient as well as feature-rich, on old,
low-powered computers and embedded boards (4f150bcd).

- **One library of the FFT layer, in the packages.** With the build option `SCM_FFT_SHARED`, on in the presets
  `package-windows` and `package-linux` (and so in `package-linux-clang`, which inherits it), `engine/src/fft.cpp` with
  its FFT library is one shared library, `scmfft`: `bin/scmfft.dll` on Windows, `bin/libscmfft.so` on Linux. The
  engine links it through `engine_core`, and the gateway links the same target instead of compiling `fft.cpp`, so that
  the gateway's FFT library is the engine's; a package build whose gateway options name another FFT library than the
  engine's stops with a message. Development and check builds (`build.ps1`, `build.sh`; the option is off by default)
  link the layer into each program as before, and the Android build refuses the option, as Section 178.4 has it.
- **What the library exports, and how the programs find it.** The 18 functions of `fft.h` carry C names
  (`extern "C"`) through one macro, `SCM_FFT_API`: exported when the library itself is built, imported by a Windows
  program that links it, and a plain C name in a build without the library. On Linux the library is compiled with
  hidden visibility and linked with `--exclude-libs,ALL`, so that the static FFTW and the static C++ runtime linked
  into it (`-static-libstdc++ -static-libgcc`, as the programs have them) keep their names inside it; MSVC exports only
  what is marked. Windows finds the DLL in the program's own folder first; on Linux the engine, the gateway and the
  recorder carry the run path `$ORIGIN`. The Windows import library is not installed, and the DLL carries the package's
  version resource as the programs do (`scm_version_resource` now writes `VFT_DLL` for a library).
- **A version, and whether a library measures.** Two functions are new in `fft.h`: `fft_interface_version`, which
  answers `kFftInterfaceVersion` (1), and `fft_backend_measures`, true for FFTW alone. The engine and the gateway
  compare the version at their start and refuse a library of another version with a line that says so, as Section
  178.5 asked; `fft_backend_measures` also replaces their test of whether `fft_backend_text` starts with "FFTW".
- **The launcher measures, on a thread of its own.** Before it starts the first engine, the launcher loads `bin/scmfft`
  itself (`LoadLibraryExW` from the library's own folder and the system's; `dlopen` on Linux), compares its version,
  and takes the five functions it calls by name, so that it still links none of the FFT code (Section 43.3, item 4). It
  measures the powers of two from 16 to 1 048 576 points that the wisdom file lacks, into the file that the engine's
  `--fftw-wisdom FILE` names or the engine's default one, and with `--fftw-wisdom off` measures nothing. Section 178.5
  found the launcher unable to stop in the middle of a length, since FFTW's planner returns only when the length is
  measured; the measurement therefore runs on a thread, and the launcher's main thread waits for it or for a stop
  (Ctrl+C or the window closing on Windows; SIGINT, SIGTERM or SIGQUIT on Linux). A stop ends the launcher's process at
  once, `TerminateProcess` on Windows and `_exit` on Linux, which run nothing more in the process, so that nothing can
  wait on the planner's lock or on the library's heap that the measuring thread may hold. Nothing else has been
  started at that point, and the library writes the wisdom file anew after each length through a file beside it
  (`save_wisdom`), so that what was measured is kept whole. `soundcardlab --measure-fft` measures and ends, for the
  package checks. On Windows the library's console lines go through its own runtime's buffer, apart from the
  launcher's, so each is flushed as it is written, as Section 178.4 found necessary.
- **`fft_wisdom` and the start scripts.** The program `fft_wisdom` is gone. `start.ps1` and `start.sh` measure nothing:
  their engine estimates the lengths the file lacks and says so once per length (Section 98.8), as does the engine of
  a development build, which has no library for the launcher to load. `build.ps1` and `build.sh` no longer start
  `fft_wisdom` among the programs they try.

The checks ran on both systems. `fft_checks` gains two checks, the version against `fft.h`'s and `fft_backend_measures`
against the backend's name; built in the Linux package's build against `libscmfft.so`, all 65 pass, the wisdom file's
checks included, which now cross the library's boundary. The Windows development build of the branch before its rebase
(48a6166e; `build.ps1 -RunChecks`, the layer linked into each program with the static FFTW) compiles with no warning and
passes every check: the engine's diagnostics, `fft_checks` with its 65 among them, the gateway's check programs and the
page checks. The package checks gain three cases. Case 1b loads the library in a process of its own: it answers version
1 as `fft.h` has it, exports each of `fft.h`'s 18 functions and none of FFTW's, and on Linux `nm -D` lists `fft.h`'s
functions alone; on Linux the engine and the gateway take it from `bin/` beside them. Case 1c runs `--measure-fft`
twice, the second run measuring nothing. Case 1d starts the launcher with a wisdom file of its own and stops it half a
second into 262 144 points, reached 5.4 s into the measurement on Linux and 5.5 s on Windows, while FFTW's planner had
seconds of that length left (131 072 points had just taken 2.25 s on Linux). The launcher ended at once on Linux, the
check measuring 0.00 s, under 5 ms, and 0.58 s after the Windows helper started, 0.5 s of which is the helper's own wait
after it sends the event; each ended with exit code 0, said that it stopped while measuring, started nothing, and left a
wisdom file of whole text (6 445 and 6 632 characters, its parentheses balanced). The Windows package passes all 152
checks, and the Linux package all 178, once the new check that the engine and the gateway take the library from `bin/`
read the whole path: its first version cut it at the first space, and the package's folder for the checks has spaces in
its name.

The programs are smaller by what Section 178.3 estimated for cases A and B together, about 11.9 MB and a zip of about
6.4 MB (Table 407). On Windows the programs take
$2.448 + (3.361 - 1.032) + (9.404 - 7.207) - 2.547 - (0.309 - 0.296) = 4.414$ MB less, where 2.448 MB is `fft_wisdom`,
3.361 and 1.032 MB the engine before and after, 9.404 and 7.207 MB the gateway, 2.547 MB the new library, and 0.296 and
0.309 MB the launcher, which grew by its loader and its thread: from 16.302 MB to 11.888 MB, 27.1 % less, and the zip
from 8.167 to 6.419 MB, 21.4 % less. On Linux the programs go from 18.427 to 13.971 MB, 24.2 % less, and the `.tar.gz`
from 9.468 to 7.447 MB, 21.3 % less. The engine lost 2.33 MB on Windows, 0.18 MB more than FFTW's 2.15 MB: the layer's
own code moved with FFTW into the library, and linker maps that would show what else made up the 0.18 MB were not made
for these builds. The library holds FFTW, the layer with its single-precision pocketfft transform, and a runtime of its
own.

*Table 408. The programs of the package before and after the FFT layer became one library, in MB (10^6 bytes), each file
unpacked and, on Windows, compressed in the zip, with the archive's size; from `package_file_sizes.py` on the packages
of version 1972+3e8ceef9 (Table 406's) and of the branch `fft-library` (1984+8115e4ef on Windows, 1985+48a6166e on
Linux, built before the branch was rebased onto main, with the same changes as 9d3679e1 to 4f150bcd). No program's
source changed between 1972+3e8ceef9 and the branch's start.*

| File | Windows before | Windows after | In the zip before | In the zip after | Linux before | Linux after |
|---|---|---|---|---|---|---|
| `engine` | 3.361 | 1.032 | 1.425 | 0.504 | 3.346 | 0.986 |
| `gateway` | 9.404 | 7.207 | 4.058 | 3.189 | 11.943 | 9.715 |
| `fft_wisdom` | 2.448 | — | 0.994 | — | 2.399 | — |
| The FFT library (`scmfft.dll`, `libscmfft.so`) | — | 2.547 | — | 1.030 | — | 2.518 |
| `recorder` | 0.793 | 0.793 | 0.359 | 0.359 | 0.556 | 0.556 |
| `soundcardlab` (the launcher) | 0.296 | 0.309 | 0.132 | 0.138 | 0.183 | 0.195 |
| All programs | 16.302 | 11.888 | 6.969 | 5.221 | 18.427 | 13.971 |
| The archive | 8.167 (zip) | 6.419 (zip) | — | — | 9.468 (`.tar.gz`) | 7.447 (`.tar.gz`) |

![Figure 520](figures/framework_package_sizes_shared.png)

*Figure 520. The programs of the Windows and the Linux package before and after the FFT layer became one library
(Table 408), each bar split by file, with the archive's size at its end: `fft_wisdom` and two of the three copies of
FFTW are gone, and the engine and the gateway have each shrunk by a little more than FFTW's 2.15 MB, which the library
now holds once.
Drawing: `scripts_archive/package_size/fig_package_sizes_shared.py`.*
