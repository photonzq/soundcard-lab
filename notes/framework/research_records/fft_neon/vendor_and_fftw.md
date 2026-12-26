# Vendor libraries and FFTW for double-precision FFTs on AArch64: the survey's record

The record behind plan Section 158: what a reading of web pages, documentation and licences found about FFTW's NEON
code for doubles, Arm Performance Libraries, NVIDIA's NVPL FFT, Huawei's KML, Apple's vDSP and Windows on Arm. No
library was built or timed and no contact details were sent anywhere. Statements carry their sources; "not found"
means not verified. The main points were spot-checked against the primary sources before Section 158 was written
(FFTW's installation manual on `--enable-neon`).

## 1. FFTW 3.3.10 and 3.3.11 on AArch64

- FFTW 3.3.11 was released on 21 April 2026, with a new `fftw_copy_plan()`, SVE kernels, LoongArch SIMD and cycle
  counters for Apple ARM, RISC-V and LoongArch (https://www.fftw.org/release-notes.html). Debian forky/sid and vcpkg
  ship 3.3.11 (https://sources.debian.org/src/fftw3/ ,
  https://raw.githubusercontent.com/microsoft/vcpkg/master/ports/fftw3/vcpkg.json).
- NEON for doubles exists on AArch64 only, through configure: release notes 3.3.5 "Double precision Neon SIMD for
  aarch64", 3.3.7 "Official support for aarch64" (https://www.fftw.org/release-notes.html); the installation manual
  lists "--enable-neon (single, double on aarch64)" (https://www.fftw.org/fftw3_doc/Installation-on-Unix.html).
  configure.ac accepts double precision with NEON only when `host_cpu` is aarch64
  (https://raw.githubusercontent.com/FFTW/fftw3/master/configure.ac). Consequences: a cross-build without the right
  `--host` is refused (FFTW issue #432, https://github.com/FFTW/fftw3/issues/432); macOS reports arm64, not aarch64
  (issue #251, https://github.com/FFTW/fftw3/issues/251); conda-forge passes `--host`/`--build`
  (https://github.com/conda-forge/fftw-feedstock/pull/107).
- Debian builds the single-precision library with `--enable-neon` on arm64 and armhf and the double-precision one
  without (`archconfflags_single := --enable-neon --with-slow-timer`, in 3.3.10-2 and 3.3.11-1:
  https://sources.debian.org/src/fftw3/3.3.10-2/debian/rules/ , https://sources.debian.org/src/fftw3/3.3.11-1/debian/rules/).
  Raspberry Pi OS derives from Debian (not checked).
- Without a cycle counter FFTW "will by default fall back on its estimator (effectively using FFTW_ESTIMATE for all
  plans)"; with `--with-slow-timer` planning is very slow (https://www.fftw.org/fftw3_doc/Cycle-Counters.html).
  configure.ac offers `--enable-armv8-cntvct-el0`, `--enable-armv8-pmccntr-el0`, `--enable-armv7a-cntvct` and
  `--enable-armv7a-pmccntr`. CNTVCT_EL0 needs user access to the virtual counter, which Linux's arm_arch_timer driver
  enables by default except on CPUs with the CNTVCT erratum
  (https://raw.githubusercontent.com/torvalds/linux/master/drivers/clocksource/arm_arch_timer.c); FFTW's README marks
  that code "not tested" (https://sources.debian.org/src/fftw3/3.3.10-2/README-perfcnt.md/). The counter runs at a
  fixed frequency, typically 24 MHz (https://cpucycles.cr.yp.to/libcpucycles-20260105/doc/counters.md.html); not
  confirmed on the Pi 4/5 or RK3588.
- `--enable-generic-simd128/256` use GCC vector extensions (3.3.5; 3.3.9 fixed the 128-bit version's arithmetic).
  `--enable-sve` is new in 3.3.11.
- FFTW's CMake build has SIMD options for SSE, SSE2, AVX and AVX2 only, nothing for NEON, ARM or SVE
  (https://raw.githubusercontent.com/FFTW/fftw3/master/CMakeLists.txt); the 3.3.7 notes call CMake support
  experimental. vcpkg's 3.3.11 port has a "neon" feature for Linux and Android on ARM only. A stock CMake build on
  Windows ARM64 is scalar; whether simd-neon.h compiles under MSVC was not checked.
- Measured NEON gains for doubles (no Cortex-A72 or A76 data found): solprop PR #25 (25 Oct 2026), FFTW bench on
  Google Axion (Neoverse V2) and Ampere Altra (Neoverse N1): double 1.16x and 1.18x single-threaded, 1.07x with 16
  threads; single 1.94x and 1.93x (https://github.com/LupoLab/solprop/pull/25). conda-forge PR #107, FFTW 3.3.11,
  bench -r 5: Apple M5 (macOS, MEASURE), r2c 1048576 double 4.89 ms without NEON, 2.92 ms with (1.7x); complex 1024
  double 2.28 to 1.32 us; Linux AArch64 (Alpine, GCC 13.2, on an Apple host) r2c 1048576 double 3.62 to 2.97 ms
  (1.2x), complex 1024 double 1.92 to 1.41 us (https://github.com/conda-forge/fftw-feedstock/pull/107). Neoverse N1
  derives from the Cortex-A76 (https://en.wikipedia.org/wiki/ARM_Neoverse ,
  https://en.wikichip.org/wiki/arm_holdings/microarchitectures/neoverse_n1).

## 2. Arm Performance Libraries (ArmPL)

- Version 26.07 (packages dated 28 Jul 2026; blog 22 Oct 2026, Neoverse V3 tuning, dense linear algebra open-sourced
  as perf-libs-linalg, no FFT news): https://learn.arm.com/install-guides/armpl/ ,
  https://raw.githubusercontent.com/spack/spack-packages/develop/repos/spack_repo/builtin/packages/armpl_gcc/package.py ,
  https://developer.arm.com/community/arm-community-blogs/b/servers-and-cloud-computing-blog/posts/arm-performance-libraries-26-07-brings-open-source-components-new-bfloat16-blas-fresh-sparse-and-matrix-apis-and-better-performance
- Platforms: Linux AArch64 (Ubuntu 22/24 .deb; AL2023, RHEL 8/9/10, SLES 15 SP6/7 .rpm; GCC 14 builds tested with GCC
  7 to 15), Windows 11 on Arm (.msi, winget), macOS on Apple silicon (.dmg, Homebrew). Raspberry Pi OS not listed.
  Compilers: GCC and NVIDIA HPC on Linux, LLVM on Linux, macOS and Windows, MSVC cl on Windows
  (https://documentation-service.arm.com/documentation/101004/2607/General-information/Access-Arm-Performance-Libraries?lang=en).
- CPUs: tuned for Neoverse V2, N2, V1, N1, AmpereOne and A64FX (24.04 notes; V3 in 26.07); other cores "fall back to
  using some defaults". Any ARMv8.0-A core runs it since 20.3; Arm staff confirmed "Cortex-A72 is supported"
  (https://web.archive.org/web/20240518225042/https://developer.arm.com/downloads/-/arm-performance-libraries/release-history ,
  https://community.arm.com/developer/tools-software/hpc/f/hpc-user-group/47248/free-arm-performance-libraries---compatibility-with-cortex-a72).
- Interface: "For Fast Fourier Transforms Arm Performance Libraries uses the same interface as FFTW3 ... Existing
  source code calling in to the supported FFTW3 functions need not be modified. Include fftw3.h as normal ... Behavior
  is based on FFTW3 at version 3.3.10."
  (https://documentation-service.arm.com/documentation/101004/2607/Fast-Fourier-Transforms-FFTs/Fast-Fourier-Transforms-FFTs-Introduction?lang=en).
  The 26.07 reference lists fftw_plan_dft_r2c_1d, fftw_plan_dft_c2r_1d, fftw_execute_dft_r2c/c2r, fftw_malloc and
  friends, the wisdom functions, the thread functions, fftw_set_timelimit, guru and MPI
  (https://documentation-service.arm.com/documentation/101004/2607?lang=en).
- Differences from FFTW: FFTW_MEASURE tests "a small number of options"; FFTW_PRESERVE_INPUT is the default in all
  cases, c2r included; FFTW_UNALIGNED supported; FFTW_CONSERVE_MEMORY "might be ignored". Wisdom is "Arm Performance
  Libraries FFT wisdom" (no statement that it matches FFTW's format); fftw_import_system_wisdom always returns 0; the
  import page documents 0 as success, the opposite of FFTW. fftw_init_threads does nothing; fftw_plan_with_nthreads is
  ignored (OpenMP threads with the _mp library); planning is thread-safe. Under MSVC cl, fftw_complex is _Dcomplex.
  (Pages under https://documentation-service.arm.com/documentation/101004/2607/Fast-Fourier-Transforms-FFTs/ and
  .../General-information/Complex-types-on-Windows?lang=en.)
- Static libraries on every platform (libarmpl_lp64.a; armpl_lp64.lib with /MD and /MT variants)
  (https://documentation-service.arm.com/documentation/101004/2607/General-information/Windows-UCRT-linkage?lang=en).
- Download sizes (HEAD requests on the 26.07 permalinks): Linux deb tar 1,051,965,440 B, rpm tar 1,061,314,560 B,
  macOS .tgz 194,086,631 B, Windows .msi 270,176,256 B. The size of the one runtime library a package would carry was
  not measured.
- Licence: "SIMPLIFIED END USER LICENSE AGREEMENT FOR FREE OF CHARGE ARM REDISTRIBUTABLES" (version 1.0, effective 24
  June 2020; packaged for ArmPL 23.10 as document 109686_23.10;
  https://documentation-service.arm.com/static/665ef1a9b726882bc0c930b0). Clause 1.1(c): "incorporating, compiling
  and/or linking the Arm Tool or components thereof into Your Software, provided that Your Software contains
  substantial additional functionality; and (ii) subject to clause 2.1 below, reproducing and redistributing the Arm
  Tool or components thereof ... only in object code form, and only as part of Your Software." Clause 2.1(a): recipients
  must be contractually bound to the licence's terms; (b) no use of Arm's marks without permission; (c) no warranties
  on Arm's behalf; (d) copyright notices preserved. 2.2 forbids reverse engineering; 7.2 lets Arm terminate at any time
  by notice, with distribution of software made before termination surviving unless terminated for breach (7.4);
  English law. The binding text for 26.07 is in its package; the 23.10 text was read.
- Published comparisons: Arm 24.10 (Grace, ArmPL vs FFTW 3.3.10 and NVPL, "best serial performance"; precision not
  stated); Arm 18.3 (ThunderX2, 3-D r2c); Poenaru et al., CUG 2021, p. 6 (GROMACS, ArmPL 1.43x over FFTW on Neoverse
  N1, probably single precision); Bari et al. 2021, p. 7 (A64FX, ArmPL "seems to be unoptimized"). No Cortex-A
  figures.

## 3. NVIDIA Performance Libraries (NVPL) FFT

NVPL 26.10 with NVPL FFT 0.6.1; CPUs Vera, Grace, GB10, Graviton 5/4/3/2, Altra and "Any CPU with Armv8.1-A or later"
(so not the Cortex-A72, ARMv8.0-A; the A76 and A55, ARMv8.2-A, meet the baseline untuned); Linux aarch64 only, glibc
2.28 or newer (https://docs.nvidia.com/nvpl/latest/index.html , https://docs.nvidia.com/nvpl/latest/introduction.html).
FFTW-compatible libnvpl_fftw.so: planner flags and wisdom have no effect, r2r/split/guru are stubs, new-array
execute needs arrays aligned to their type; no static libraries documented
(https://docs.nvidia.com/nvpl/latest/fft/index.html , https://docs.nvidia.com/nvpl/latest/fft/api/index.html).
NVIDIA Software License Agreement section 1.3 permits distributing the binaries inside an application with material
additional functionality (https://docs.nvidia.com/nvpl/latest/license.html).

## 4. Huawei Kunpeng Math Library (KML)

Available only on Kunpeng processors ("exits abnormally" elsewhere, from search snippets of
https://www.hikunpeng.com/document/detail/en/kunpengaccel/math-lib/devg-kml); FFTW-like API with kml_fft_ prefixes;
the BoostKit licence forbids redistribution and publishing performance data (quoted by https://docs.rs/crate/rstsr-kml-ffi/latest;
primary text not found). Not usable on the boards.

## 5. Apple Accelerate vDSP (for a later macOS port)

vDSP_create_fftsetupD / vDSP_fft_zripD (power of two) and vDSP_DFT_zrop_CreateSetupD / vDSP_DFT_ExecuteD (lengths
f·2^n, f = 1, 3, 5, 15, n >= 4); split-complex data, DC and Nyquist packed in element 0, forward scaled by 2 and inverse
by N (https://developer.apple.com/documentation/accelerate/vdsp_fft_zripd and the vDSP programming guide). A backend
of its own; nothing to redistribute.

## 6. Windows on Arm

ArmPL is the only vendor CPU library with double FFTs found for Windows on Arm (MSVC and clang, static and DLL).
Nothing from Microsoft; Qualcomm's QSML was BLAS only and its Windows software page lists no CPU FFT
(https://www.qualcomm.com/news/onq/2016/04/guest-blog-introducing-qualcomm-snapdragon-math-libraries ,
https://www.qualcomm.com/developer/windows-on-snapdragon/software).

## 7. FFTW's licence, and oneMKL on ARM

FFTW is under the GNU GPL; "Non-free licenses may also be purchased from MIT" (https://www.fftw.org/ ,
https://www.fftw.org/faq/section1.html). oneMKL supports Intel 64 processors only; Intel staff said Apple ARM is not
supported and not planned
(https://www.intel.com/content/www/us/en/developer/articles/system-requirements/oneapi-math-kernel-library-system-requirements-2025.html ,
https://community.intel.com/t5/Intel-oneAPI-Math-Kernel-Library/Apple-Arm-Chip-Support/m-p/1445569).

## Not found or not verified

FFTW double measurements on Cortex-A72 or A76; ArmPL or NVPL figures on Cortex-A cores; ArmPL on Raspberry Pi OS; the
size of ArmPL's one runtime library; ArmPL's wisdom format against FFTW's; the EULA text inside the 26.07 package; the
primary KML licence; simd-neon.h under MSVC. SVE on the boards' cores was not part of the survey; checked afterwards,
the Cortex-A72 (ARMv8.0-A) and the A76 and A55 (ARMv8.2-A) carry no SVE, which Arm's Cortex-A cores first have
with ARMv9-A (https://en.wikipedia.org/wiki/Comparison_of_ARM_processors).

The helper that read Arm's documentation service (its pages render in JavaScript) is
`scripts_archive/fft_neon/armdocs.py`.
