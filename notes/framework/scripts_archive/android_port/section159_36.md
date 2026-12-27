### 159.36 PFFFT in the Android build, as the user chose: PFFFT for its lengths and pocketfft for the others, with a scratch per thread for the inverse

After Sections 159.30 and 159.33 the user decided to pull PFFFT in and build the Android version with it. Of the
choices of Section 158.6, that settles item 1 for the Android build: PFFFT for its lengths and pocketfft for the
others. It also settles item 4, the Android build only: the computers' packages keep FFTW, with NEON on ARM boards as
Section 158.10 built it. For item 3, the inverse's scratch, the user chose a buffer for each thread, allocated at the
longest length rather than grown ("for simplicity no need to grow it, just allocate for the max length").

**What was pulled in.** `engine/third_party/pffft` holds marton78's fork at its release v1.3.2 (commit `74d3570c5f29`,
29 November 2026): the files of the double-precision transform, copied unchanged, with the fork's licence
(`LICENSE.txt`, FFTPACK's notice from UCAR with the PFFFT authors' copyrights). These are `pffft_double.h` and
`pffft.h`; `pffft_double.c`, `pffft_common.c`, `pffft_priv_impl.h` and `fmv.h`; and `pf_double.h` with the processor
headers it includes, each of which defines its code only on its own processor. A `README.md` records the release and
the files. Nothing of the fork's own build came in, neither its CMake files nor its tests, and the files hold no code
that identifies the processor.

**What fft.cpp does with it.** In the pocketfft branch, under `SCM_PFFFT`:

- a plan holds a PFFFT setup for a length that PFFFT transforms (`pffftd_is_valid_size`, $N = 2^a 3^b 5^c$ with
  $a \geq 5$) up to `kFftLongestMeasured`, 1048576, and a pocketfft plan for any other length, as before;
- the forward transform runs `pffftd_transform_ordered` in the caller's work array and moves $\mathrm{Re}\,X_{N/2}$
  from the slot of $\mathrm{Im}\,X_0$ to slot $N$, zeroing both imaginary parts, which is `fft.h`'s layout;
- the inverse packs the half spectrum back into PFFFT's order, transforms in place and scales by $1/N$, with the
  thread's scratch of `kFftLongestMeasured` doubles, $1048576 \times 8\ \mathrm{B} = 8\ \mathrm{MiB}$ for each thread
  that runs an inverse, allocated at its first inverse and kept until the thread ends;
- the programs' start message names the backend as "PFFFT 1.3.2 (NEON) for its lengths, pocketfft for the others";
- off AArch64 the file stops the compiler, since PFFFT's AVX code needs 32-byte arrays where the callers pass any.

**The build.** The options `ENGINE_PFFFT` and `GATEWAY_PFFFT` (`engine/cmake/scm_pffft.cmake`: AArch64 only, the two
C files as a static library compiled without warnings of their own) exclude FFTW and oneMKL, and the Android presets
turn both on. `fft_checks` gains two lengths that PFFFT takes besides its powers of two, $480 = 2^5 \cdot 3 \cdot 5$
and $3072 = 2^{10} \cdot 3$.

**The checks.** The Android build (`build_android.sh --checks` on the Linux test computer, from HEAD with only this
change's files, into a build folder of its own) gave no compiler warning. The engine and the gateway both configured
"PFFFT 1.3.2 for its lengths, pocketfft for the others", and `libengine.so` and `libgateway.so` define PFFFT's 25
functions, while `librecorder.so` defines none, since the recorder makes no transform. PFFFT's own library imports
`malloc`, `free`, `printf`, `fprintf`, `fwrite`, `sincos`, `stderr` and the stack guard, none of which is among the
calls that Android forbids to apps (Section 159.27). The libraries' other imports that carry the names of those lists,
`setgid`, `setgroups` and `setuid` in `libgateway.so` and `syscall` and `syslog` in all three, were there before this
change, and Section 159.27 accounts for them. On the Linux test computer `fft_checks` passed every check with pocketfft
(53) and with FFTW (63), the two new lengths among them, again without a compiler warning, so the computers' builds
transform as before. `fft_checks` has not run on the phone, the only place where PFFFT's NEON code runs; that run
waits for the user's word.

**The licence.** PFFFT's licence asks that its notice come with every binary that holds it. The copies of the licences
in the pages' licenses folder that the user chose for every package (Section 166) take it in a build with PFFFT.
