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