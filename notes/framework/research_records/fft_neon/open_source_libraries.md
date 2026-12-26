# Open-source FFT libraries with NEON kernels for doubles: the survey's record

The record behind plan Section 158: which open-source FFT libraries usable from C or C++ have a permissive licence and
NEON (AArch64 Advanced SIMD, `float64x2_t`) kernels for double-precision real transforms, read from their sources,
documentation and licences and from published benchmarks. Nothing was built or timed. Benchmark numbers marked "read
from chart" were taken from the charts' drawn positions and are good to a few per cent. "Not found" means not
verified. The licence of the PFFFT fork, its NEON guard and alignment rule, its length rule and aliasing notes,
ducc0's licence statement, pocketfft's vector loops and SLEEF's length rule were spot-checked against the files before
Section 158 was written.

## Two findings that bear on every comparison

- FFTW has NEON for doubles on AArch64 only when configured with `--enable-neon`
  (https://www.fftw.org/fftw3_doc/Installation-on-Unix.html); Debian passes it to the single-precision build only
  (https://salsa.debian.org/science-team/fftw3/-/raw/master/debian/rules), so a distribution's double libfftw3 on
  arm64 is very likely scalar. One data point on an Apple M1 Pro, 4096-point r2c in double: FFTW with NEON 4.55 us,
  without 7.82 us, pocketfft 7.9 us (https://github.com/dsego/fft-fun).
- pocketfft uses vectors only to batch several 1-D lines (`while (it.remaining()>=vlen)` in general_nd, general_r2c
  and general_c2r of pocketfft_hdronly.h, https://raw.githubusercontent.com/mreineck/pocketfft/cpp/pocketfft_hdronly.h);
  a single 1-D transform runs scalar.

## Candidates that meet both conditions

### PFFFT, the marton78 fork (https://github.com/marton78/pffft)

1. Licence: BSD-3-Clause-style text with the UCAR 2004 (FFTPACK), Pommier 2013, Ayguen 2019 and Mambro 2020 notices;
   binary redistribution reproduces the notice; a non-endorsement clause for NCAR/UCAR; no patent or citation clause
   (https://raw.githubusercontent.com/marton78/pffft/master/LICENSE.txt). Pommier's original is single precision only
   (https://bitbucket.org/jpommier/pffft/raw/master/README.md).
2. NEON for doubles: intrinsics in src/simd/pf_neon_double.h, four doubles as two `float64x2_t` (SIMD_SZ 4), guarded by
   `__ARM_NEON` with `__aarch64__`/`__arm64__` or `_M_ARM64`; `VREQUIRES_ALIGN 0`
   (https://raw.githubusercontent.com/marton78/pffft/master/src/simd/pf_neon_double.h). v1.2.0 replaced an AVX
   emulation shim by native intrinsics (https://github.com/marton78/pffft/releases). 32-bit ARM double is scalar; no SVE.
   AArch64 always uses NEON; per-CPU tuning thresholds from a table keyed by implementer and part
   (pffft_default_tuning, pffft_new_setup_tuned); the row chosen on big.LITTLE chips was not verified.
3. Real and complex, forward and backward, in double (pffftd_*;
   https://raw.githubusercontent.com/marton78/pffft/master/include/pffft/pffft_double.h).
4. Lengths N = 2^a 3^b 5^c with a >= 5 (real transforms need a multiple of 32, complex of 16); every power of two from
   32; benchmarks to 2^22.
5. pffftd_transform_ordered gives canonical order except that DC and Nyquist are packed into the first complex entry
   (N doubles in all); pffftd_transform gives an internal order; no scaling (backward of forward = N x). "input and
   output may alias."
6. Alignment: "32 bytes on x86 and powerpc"; NEON double needs none; pffftd_aligned_malloc gives 64 bytes
   (https://raw.githubusercontent.com/marton78/pffft/master/src/pffft_common.c).
7. The setup is read-only and "can be shared by many threads"; each call takes a work array of N doubles (2N complex);
   with a null work array the transform takes it from the stack on every call, which the header warns can overflow a
   thread's stack for large N.
8. No measuring or wisdom; deterministic setup plus the tuning table (benchmarks/tune.py calibrates a new CPU).
9. CMake (PFFFT_USE_TYPE_DOUBLE, target PFFFT::PFFFT), C99 core with a C++ wrapper. Binary size not found.
10. Releases v1.0.0 (2026-02-27), v1.2.0 (2026-11-03), v1.3.0, v1.3.1, v1.3.2 (2026-11-29); commits to 2026-12-20
    (https://api.github.com/repos/marton78/pffft/releases). The pace of change argues for pinning a tag.
11. AArch64 benchmarks (docs/benchmarks.md; real f64, GFLOPS = 2.5 N log2 N / t, FFTW 3.3.10 built with NEON; read from
    chart): Neoverse N2, Linux, 3.38 GHz, at 1k / 4k / 16k / 64k / 256k / 1M: PFFFT 15.5 / 15.4 / 15.4 / 14.8 / 14.5 /
    14.2; FFTW measured 10.2 / 10.0 / 9.1 / 8.5 / not drawn / not drawn; FFTW estimated 8.1 / 8.3 / 8.3 / 6.7 / 6.3 / 6.1;
    pocketfft 7.5 / 7.6 / 6.8 / 6.8 / 6.3 / 6.4; Ooura about 7
    (https://raw.githubusercontent.com/marton78/pffft/master/docs/benchmarks/neoverse-n2-linux.svg). MediaTek MT6878
    (Cortex-A78 class), Android 16, 2.48 GHz: PFFFT 11.9 / 11.5 / 9.7 / 9.0 / 5.4 / 4.5; FFTW measured 8.2 / 8.0 / 6.7 /
    6.0 / not drawn; FFTW estimated 8.0 / 8.0 / 6.0 / 5.1 / 3.4 / 2.5; pocketfft 5.8 / 5.8 / 3.4 / 3.4 / 2.2 / 1.8
    (https://raw.githubusercontent.com/marton78/pffft/master/docs/benchmarks/mediatek-mt6878-android.svg). Geometric-mean
    speed-ups over FFTW measured for real transforms, both precisions mixed: 1.18 (M2), 1.27 (iPhone), 1.45 (MediaTek),
    1.53 (N2). No Raspberry Pi, RK3588 or Graviton numbers.

### SLEEF's DFT library, libsleefdft (https://github.com/shibatch/sleef)

1. BSL-1.0, no attribution needed for binary-only distribution (https://spdx.org/licenses/BSL-1.0.html); links TLFloat,
   also BSL-1.0 (https://github.com/shibatch/tlfloat); linked as -lsleefdft -lsleef -ltlfloat (https://sleef.org/dft.xhtml).
2. Built for "advsimddp" and fixed-length SVE variants
   (https://raw.githubusercontent.com/shibatch/sleef/master/src/dft/CMakeLists.txt); AdvSIMD helpers on `float64x2_t`
   (https://raw.githubusercontent.com/shibatch/sleef/master/src/arch/helperadvsimd.h); butterflies generated at build
   time; run-time dispatch by probing each ISA under a SIGILL trap
   (https://raw.githubusercontent.com/shibatch/sleef/master/src/dft/dft.cpp).
3. Complex and real, forward and backward, single and double, 1-D and 2-D (https://raw.githubusercontent.com/shibatch/sleef/master/include/sleefdft.h).
4. "Currently, power-of-two sizes can be only specified" (https://sleef.org/dft.xhtml); n >= VECWIDTH^2; to 2^24.
5. Default real output N/2+1 complex (n+2 doubles), as FFTW (dft.cpp; https://github.com/shibatch/sleef/issues/299);
   SLEEF_MODE_ALT gives a packed layout; no 1/N on the default paths.
6. Arrays from Sleef_malloc in the documentation's examples; the alignment value is not stated.
7. 1-D plans keep per-thread scratch in a map keyed by thread id; 2-D plans are not safe; multithreaded by default,
   SLEEF_MODE_NO_MT turns that off.
8. SLEEF_MODE_ESTIMATE or SLEEF_MODE_MEASURE; plan files (SleefDFT_setPlanFilePath, SLEEFDFTPLAN) keyed by a CPU-ID
   string, with file locking (https://raw.githubusercontent.com/shibatch/sleef/master/src/dft/dftcommon.cpp).
9. CMake with -DSLEEF_BUILD_DFT=True; host code generators; TLFloat; its cross-compilation support "will soon be removed"
   (https://sleef.org/compile.xhtml).
10. 3.9.0 (2025-03-26, the DFT rewritten in C++), 3.8 (2025-01-28); later commits documentation only.
11. SLEEF's M1 Pro chart (double complex, single-threaded, Mflops; against Ubuntu's FFTW 3.3.10, whose double build
    likely lacks NEON): 2^10 21923 vs 20718, 2^16 17472 vs 11150, 2^20 14023 vs 5453 (https://sleef.org/dftm1dp.png).
    KFR's chart "Double Real Forward In-place FFT" on NEON (Apple silicon implied; read from chart) at 1k / 4k / 16k /
    64k / 256k / 1M: SLEEF 3.9.0 18.9 / 18.6 / 15.8 / 14.9 / 14.3 / 13.1; FFTW 3.3.10 with NEON 22.4 / 20.9 / 21.0 /
    17.8 / 15.1 / 14.6; pocketfft 13.2 / 14.1 / 10.8 / 11.1 / 9.9 / 8.9
    (https://www.kfrlib.com/benchmark/NEON/Double%20Real%20Forward%20In-place%20FFT.svg).

### ducc0's FFT component (https://gitlab.mpcdf.mpg.de/mtr/ducc; mirror https://github.com/mreineck/ducc)

1. The package is GPL-2.0-or-later; the FFT component and its internal dependencies are also under BSD-3-Clause, the
   user's choice (README, "Licensing terms"); the files carry both headers. The PyPI classifier says GPLv2+ only.
2. NEON intrinsics in infra/simd.h; SVE with a fixed vector length through GCC vector extensions; with GCC >= 12 and
   libstdc++, std::experimental::simd; vectors "also within a single 1D transform (except for the shortest ones)";
   the pointer-level plan pocketfft_r<T>(n, vectorize = false, nthreads = 1) needs vectorize = true
   (https://raw.githubusercontent.com/mreineck/ducc/ducc0/src/ducc0/fft/fft.h).
3. c2c, r2c, c2r, r2r, any dimension. 4. Any length. 5. N/2+1 complex; a scale factor argument.
6. No alignment requirement found. 7. Const exec methods, thread-local scratch.
8. No measuring. 9. C++20 (a C++17 layer); headers plus infra/threading.cc; the C++ interface "not ... stable".
10. Commits to 2026-12-25; PyPI 0.42.0 (2026-10-20).
11. x86 only (Ryzen 7 7840U, relative to FFTW 3.3.11 MEASURE, single / double): 1-D N > 1024 0.8 / 0.95; N <= 1024
    1.0 / 1.2. No AArch64 numbers.

### RustFFT with realfft (https://github.com/ejmahler/RustFFT, https://github.com/HEnquist/realfft)

MIT OR Apache-2.0 and MIT; NEON for `float64x2_t` since 6.1 (src/neon/neon_vector.rs); complex only, realfft builds
r2c/c2r on a half-length complex FFT and uses its input as scratch; any length; a C++ program would need cargo, a shim
crate exporting C functions and the Rust runtime; 6.4.1 (2025-09-17); no AArch64 double benchmarks found.

### zldsp_fft on Google Highway (https://github.com/ZL-Audio/zldsp_fft)

Apache-2.0; Highway's SSE2, SSE4, AVX2 and NEON targets; double and float, c2c and r2c, powers of two; a real round trip
scales by N/2; buffers aligned to its scratch alignment; const plans shareable with own scratch; C++20 headers plus
Highway; new in 2026 (14 stars); ARM charts exist but were not readable as numbers.

### Marginal: OTFFT (DEWETRON fork, MIT) and PhastFT (Rust, MIT OR Apache-2.0)

OTFFT's NEON code runs on Apple silicon only ("Still open: Linux AArch64",
https://raw.githubusercontent.com/DEWETRON/otfft/master/docs/ROADMAP.md), its real FFT writes the full N-point
spectrum, one object per thread, slower than FFTW for real transforms on an M4 (1.01 to 1.27 times FFTW's time).
PhastFT: fearless_simd with NEON, f64 r2c/c2r, powers of two, the Rust integration cost of RustFFT.

## Libraries that fail, and why

- pocketfft (BSD-3-Clause): no NEON for one 1-D transform (above).
- KissFFT (BSD-3-Clause): no NEON (SSE float only); a real cfg holds a scratch buffer, not shareable.
- Ne10 (BSD-3-Clause): NEON FFT for float32, Q31 and Q15 only (https://projectne10.github.io/Ne10/doc/group__C2C__FFT__IFFT.html); last commit 2018.
- FFTS (BSD-style): NEON for float32x4_t only; unmaintained.
- muFFT (MIT): single precision only, no NEON yet.
- Ooura (permissive, its own notice): double but scalar C; packed layout with the opposite sign.
- meow_fft (0BSD): float only.
- KFR: NEON double and fast (about 19.6 to 22.9 GFLOPS on KFR's chart), but GPLv2+ or commercial.
- Arm Compute Library (MIT): NEFFT1D takes F32 only.
- Google Highway: no FFT module of its own.
- CMSIS-DSP (Apache-2.0): arm_rfft_fast_f64 stops at 4096 points; no NEON f64 path found.
- OpenCV cv::dft (Apache-2.0): SIMD for float only.
- OxiFFT (Apache-2.0): calls itself "a 99% Rust port of FFTW3"; slower than FFTW by its own account.
- DustFFT: SSE2 only, no licence stated. afft: a prototype without NEON.
- FFTW (GPL-2.0-or-later) and Arm Performance Libraries (Arm's EULA): fast, but not permissive (see the vendor record).

## The differences a backend of fft.h would absorb

Layout: FFTW, pocketfft's own N/2+1 form, SLEEF (default), ducc0, realfft and PhastFT give N/2+1 complex values; PFFFT's
ordered output is N doubles with Re X_{N/2} in the imaginary slot of X_0. Scaling: all unscaled, pocketfft and ducc0
with a factor argument. Alignment: PFFFT 32 bytes with AVX, none with NEON; SLEEF wants Sleef_malloc'd arrays; the
others none. Threads: PFFFT setups, pocketfft and ducc0 plans and RustFFT objects shareable; SLEEF 1-D plans keep
per-thread scratch; KissFFT, OTFFT and Ne10 objects not shareable. Planning: only SLEEF measures and keeps plan files.
Lengths: PFFFT 2^a 3^b 5^c with a >= 5, SLEEF powers of two, pocketfft, ducc0 and RustFFT any.
