## 94. oneMKL as a build option for the double-precision transforms

FFTW makes a package that links it GPL as a whole (Section 73, `licenses/README.txt`). The performance review timed
oneMKL 2025.0 single-threaded on the Linux test computer at 0.80 to 1.42 times FFTW's time over the lengths of its
table, 16 to 4 194 304 points, and 2.3 to 3.2 times faster than pocketfft (`performance_review.md`, "pocketfft takes
about three times as long as the libraries that use SIMD within one transform"). The user asked for a build with oneMKL
to be possible, FFTW remaining the default, oneMKL linked dynamically, its DLLs copied beside the programs for the
checks, and the procedure written in `BUILDING.md` ("oneMKL instead of FFTW").

### 94.1 The transform through oneMKL's DFTI

`engine/src/fft.cpp` has a third double-precision backend under `SCM_MKL`, beside FFTW (`SCM_FFTW`) and pocketfft. It
calls oneMKL's own interface, DFTI, through the single dynamic library `mkl_rt`:

- Before the first oneMKL call, once per process, it chooses the LP64 interface and the sequential threading layer
  (`mkl_set_interface_layer`, `mkl_set_threading_layer`, which oneMKL takes only before any other call). A transform
  then runs on the thread that calls it, as FFTW's and pocketfft's do, and needs neither OpenMP nor TBB.
- A plan is a committed DFTI descriptor of a real transform of $N$ points in double precision, out of place, its half
  spectrum as $N/2 + 1$ complex pairs (`DFTI_COMPLEX_COMPLEX`), the layout `fft.h` gives; the backward descriptor is
  scaled by $1/N$ and made on the first inverse, as FFTW's inverse plan is.
- The forward transform copies the input into the caller's work array first, and the inverse into an array of its
  own, so that the caller's input is never touched and the output may be the input's array, as `fft.h` allows. The
  inverse sets the imaginary parts of $X_0$ and, for even $N$, $X_{N/2}$ to zero, which `fft.h` says are ignored.
- oneMKL has no planner to measure: its plans are made at once, `fft_reald_create_reused` is `fft_reald_create`, and
  `fft_planning_configure` keeps no wisdom. The programs' start line reads `FFT: oneMKL 2025.0.0, sequential`.

### 94.2 The build

The options `ENGINE_MKL` and `GATEWAY_MKL` (off by default) take oneMKL from `MKL_ROOT` through
`engine/cmake/scm_mkl.cmake`, which finds `mkl_dfti.h` and `mkl_rt`'s library in a conda prefix (`Library\include` and
`Library\lib` on Windows, `include` and `lib` on Linux) or in oneMKL's own folder. Either option together with FFTW's
stops the configuration. Before anything that links the engine's or the gateway's library is built, seven libraries are
copied beside the programs: `mkl_rt`, `mkl_core`, `mkl_sequential` and the four processor variants `mkl_def`, `mkl_mc3`,
`mkl_avx2` and `mkl_avx512`, of which `mkl_rt` loads the one for the processor, about 283 MB in all. On Windows the
programs link `mkl_rt.lib` and load the DLLs from their folder; the DLLs' import tables, read by
`scripts_archive/fft_mkl/pe_imports.py`, name only `KERNEL32.dll` (the variants delay-load `mkl_core.2.dll`). On Linux
an eighth, `libmkl_intel_lp64.so.2`, is copied too: there `mkl_rt` loads the LP64 interface as a library of its own,
which on Windows is inside `mkl_rt.2.dll`. The programs link the copied `libmkl_rt.so.2` through a link name
`libmkl_rt.so` beside it (by its versioned name CMake passed `-lmkl_rt`, which found nothing), with the build folder as
their run path, and `libmkl_rt.so.2` finds the others beside itself (its RPATH names its own folder).
`build.ps1 -Mkl on` and `build.sh --mkl on` pass the options with the folder `mkl` of the dependency folder (or
`-MklDir`, `--mkl-dir`), leave FFTW out, refuse `-Fftw on`, and write `fft: oneMKL, dynamic, ..., version 2025.0.0` into
`build-info.txt`. The package presets keep FFTW.

oneMKL comes under the Intel Simplified Software License (October 2022, the conda package's `info/licenses`): the
binaries may be used and redistributed without modification, with Intel's notice and these terms, and may not be
reverse engineered. A build with oneMKL holds no GPL code; a folder of it passed on would need that licence beside the
DLLs, which the package scripts do not add, since packages stay with FFTW.

### 94.3 Checks

On Windows, with oneMKL 2025.0.0 from conda's `mkl-devel` in the dependency folder, `build.ps1 -Mkl on -RunChecks`
built both programs with oneMKL without a compiler warning, copied the seven DLLs into both build folders, and passed
all 69 check programs: the 8 engine diagnostics, the 34 gateway check programs and the 27 page checks. `fft_checks`
passed its 49 checks: the transforms within $4.4 \times 10^{-16}$ of $\sum_n |x_n|$ of a direct DFT and of pocketfft,
arrays of another alignment and the output on the input, the inverse, no wisdom file written, plans made from four
threads at once, one plan used by four threads at once (800 transforms and round trips, each the same as the plan's
alone), and `mkl_get_max_threads` 1. `build-info.txt` reads `fft: oneMKL, dynamic (mkl_rt, its DLLs beside the
programs), version 2025.0.0`. The default build after it (`build.ps1 -RunChecks`, FFTW) passed the same 69 programs,
`fft_checks` with 52 checks, the shared plan's among them.

On the Linux test computer, with oneMKL 2025.0.0 from conda's `mkl-devel` in `~/soundcard-deps/install/mkl`,
`build.sh --mkl on --run-checks` built both programs with oneMKL and passed all 42 check programs that run there: the 8
engine diagnostics and the 34 gateway check programs (the page checks were skipped, as that computer has no Node.js).
`fft_checks` passed its 49 checks, the largest error $5.6 \times 10^{-16}$ of $\sum_n |x_n|$. `ldd` shows both programs
taking `libmkl_rt.so.2` from their build folder and `libstdc++.so.6` from the system, and `LD_DEBUG=files` showed
`fft_checks` loading `libmkl_rt`, `libmkl_intel_lp64`, `libmkl_core`, `libmkl_sequential` and `libmkl_avx2` from the
build folder. The copies take 313 MB per build folder. Three faults on Linux came first, each fixed in
`engine/cmake/scm_mkl.cmake`. Linked from conda's folder, the programs' run path named that folder, and `ldd` showed
them loading its `libstdc++.so.6` and `libgcc_s.so.1` (gcc 15.2's, which conda installs with `mkl-devel`) instead of the
system's; the libraries are therefore copied beside the programs as on Windows (`edit_linux_copy_libs.py`). Linked by
the copy's versioned name, CMake passed `-lmkl_rt`, which found no `libmkl_rt.so`; a link name is now made beside it
(`edit_linux_link_name.py`). And every transform stopped the program with "Intel oneMKL FATAL ERROR: Cannot load
libmkl_intel_lp64.so.2" until that library was copied too (`edit_linux_interface_lib.py`). The Linux computer's
processor took the `avx2` variant; which one the Windows laptop took was not looked at, and the other variants were
copied without being exercised. Both computers' build folders were built again without the option afterwards, for FFTW.

The first run on Windows showed a fault of `build.ps1`, fixed with the option: PowerShell gives a one-element array
from an `if` or a `switch` as a plain string, onto which `+=` joined the next options as text, so that `-Mkl on`
reached CMake as `-DENGINE_FFTW=OFF-DENGINE_MKL=ON -DMKL_ROOT=...`, a true value of `ENGINE_FFTW`, and the engine was
built with FFTW. `-Hdf5 off` had the same fault for `GATEWAY_HDF5` before (`fix_build_ps1_arrays.py`). The option's
first commit also wrote `build.sh` without its executable mode, which the Linux checkout refused to run; the next
commit gave it back (`fix_build_sh_mode.py`).

Not measured: the programs' speed with oneMKL against FFTW, for which the performance review's table gives the
transforms alone.
