### 159.30 FFTW or one of Section 158's libraries on the phone: FFTW takes a cross-build of the patched FFTW and two options, and none of the GitHub builds of FFTW for Android has NEON in double precision

The user asked what it would take to use FFTW, or one of the ARM libraries that Section 158 surveyed, on the phone, and
pointed to the GitHub repositories that build FFTW for Android, Lauszus/fftw3-android in particular. On the phone the
double-precision transforms of `fft.h` run on pocketfft today: `build_android.sh` leaves FFTW out ("FFTW, zlib-ng and
HDF5 stay out"), so neither `ENGINE_FFTW` nor `GATEWAY_FFTW` is on, and pocketfft runs one transform without vectors
(Section 158.4, finding 3). The engine's FFTW branch (`SCM_FFTW`) and the dependency script's NEON patch (Section
158.10) exist already, so FFTW needs no code in `fft.cpp`; it needs a build of FFTW for Android and the two options.
This subsection sets out what the published phone figures say about speed, what the build takes, what the phone changes
at run time, what the GitHub builds do, what Section 158's other candidates take on Android, the licences, which the
user decided the web pages carry, and the choices left. It rests on the program's build files, FFTW 3.3.10's source and
the NDK's toolchain files on the Linux test computer, the repositories' build scripts, Android's seccomp lists and
Arm's install guide; nothing was built, run or timed for it.

**What the published phone figures say.** PFFFT's chart for a MediaTek MT6878 phone (Cortex-A78-class cores, Android
16, 2.48 GHz, FFTW 3.3.10 built with NEON; `research_records/fft_neon/open_source_libraries.md`, item 11, read from
<https://raw.githubusercontent.com/marton78/pffft/master/docs/benchmarks/mediatek-mt6878-android.svg>) gives, for real
double-precision transforms of 1k, 4k, 16k, 64k, 256k and 1M points, in FFTW's "GFLOPS" ($2.5\,N\log_2 N/t$, Section
158.3):

- PFFFT 11.9, 11.5, 9.7, 9.0, 5.4 and 4.5;
- FFTW with measured plans 8.2, 8.0, 6.7 and 6.0, not drawn beyond 64k;
- FFTW with estimated plans 8.0, 8.0, 6.0, 5.1, 3.4 and 2.5;
- pocketfft 5.8, 5.8, 3.4, 3.4, 2.2 and 1.8.

Against pocketfft, FFTW's estimated plans run from $8.0/5.8 = 1.38$ (1k) to $6.0/3.4 = 1.76$ (16k) times as fast, its
measured plans from $8.0/5.8 = 1.38$ (4k) to $6.7/3.4 = 1.97$ (16k) times, and PFFFT from $11.5/5.8 = 1.98$ (4k) to
$9.7/3.4 = 2.85$ (16k) times. A transform's time follows from the chart's value $P$ as $t = 2.5\,N\log_2 N / P$. At
$N = 65536$, $\log_2 N = 16$ and $2.5 \times 65536 \times 16 = 2.62 \times 10^{6}$, so pocketfft takes
$2.62 \times 10^{6} / (3.4 \times 10^{9}\ \mathrm{s^{-1}}) = 0.77$ ms, FFTW with measured plans
$2.62 \times 10^{6} / (6.0 \times 10^{9}\ \mathrm{s^{-1}}) = 0.44$ ms and PFFFT
$2.62 \times 10^{6} / (9.0 \times 10^{9}\ \mathrm{s^{-1}}) = 0.29$ ms. At $N = 2^{20}$,
$2.5 \times 1048576 \times 20 = 5.24 \times 10^{7}$, so pocketfft takes
$5.24 \times 10^{7} / (1.8 \times 10^{9}\ \mathrm{s^{-1}}) = 29$ ms, FFTW with estimated plans
$5.24 \times 10^{7} / (2.5 \times 10^{9}\ \mathrm{s^{-1}}) = 21$ ms and PFFFT
$5.24 \times 10^{7} / (4.5 \times 10^{9}\ \mathrm{s^{-1}}) = 11.7$ ms. The test phone's cores may differ from the
chart's, and the transforms' share of the engine's time on the phone has not been measured; with the share $s$ and a
transform $r$ times faster, a spectrum segment takes $(1 - s) + s/r$ of its former time (Section 158.3).

**What the build of FFTW takes.**

- A cross-build in the dependency script. `build_deps_linux.sh` picks FFTW's options by `uname -m`, the processor of
  the computer it runs on, which for the phone's build is the x86-64 Linux test computer. The phone's FFTW would come
  from a mode of its own, an option of the script or a script beside it, that runs FFTW's CMake build with the NDK's
  toolchain file and the presets' settings (`ANDROID_ABI=arm64-v8a`, `ANDROID_PLATFORM=android-28`), on the same FFTW
  3.3.10 archive and checksum after `fftw_version.cmake` and `fftw_neon.cmake`, with the Linux build's options (static,
  position-independent, double precision only, no threads, no OpenMP) and `-DENABLE_NEON=ON -DENABLE_ARMV8_CNTVCT=ON`,
  into an install folder of its own. The patched tree builds the x86-64 libraries as before (Section 158.9), so the
  patch can stay applied in the one source folder.
- The patch's processor guard passes. `fftw_neon.cmake` admits NEON in double precision only when
  `CMAKE_SYSTEM_PROCESSOR` is `aarch64`, `arm64` or `ARM64`. The NDK on the Linux test computer, r30 (30.0.16248370),
  includes `android-legacy.toolchain.cmake` unless told otherwise (`build/cmake/android.toolchain.cmake`, lines 47 to
  57: "Default to the legacy toolchain file"), and that file sets `CMAKE_SYSTEM_PROCESSOR` to `aarch64` for arm64-v8a
  (`build/cmake/android-legacy.toolchain.cmake`, line 332; the NDK's sources at
  <https://android.googlesource.com/platform/ndk/+/refs/heads/main/build/cmake/>).
- FFTW's configuration works in a cross-build. Its `CMakeLists.txt` tests the target by compiling only
  (`check_include_file`, `check_prototype_definition`, `check_symbol_exists`, `check_type_size`), with no `try_run`, and
  two of the repositories below build it with the NDK's toolchain file.
- The program's CMake has to find it. The engine and the gateway call `find_package(FFTW3 CONFIG REQUIRED)`, given
  `FFTW3_ROOT`. The NDK's toolchain file sets `CMAKE_FIND_ROOT_PATH_MODE_PACKAGE` to `ONLY` unless it is set already
  (`android-legacy.toolchain.cmake`, lines 319 to 320), which keeps the search for packages under the cross-build's
  root paths, so an install folder in the home directory named by `FFTW3_ROOT` would not be found. The Android presets
  would give `FFTW3_DIR`, the folder of `FFTW3Config.cmake`, or set `CMAKE_FIND_ROOT_PATH_MODE_PACKAGE` to `BOTH`
  before the toolchain file runs; which of the two works has not been tried. `build_android.sh` would then configure
  both projects with `ENGINE_FFTW` and `GATEWAY_FFTW` on, `fft_wisdom` would come with the engine's build as on Linux,
  and `fft_backend_text` would report "FFTW 3.3.10 (neon)" (Section 158.10).
- Each library carries its own copy. `libengine.so` and `libgateway.so`, the latter through `gateway_lib`, which
  compiles the engine's `fft.cpp`, each carry the FFTW code they use, and so does `librecorder.so` if its code reaches
  `fft.cpp`; what that adds to the APK has not been measured.

**What the phone changes at run time.**

- The NEON probe. FFTW's `simd-support/neon.c` tests for NEON by running its probe word under a handler for SIGILL,
  set with `signal` and left with `longjmp`, wherever `unix` or `linux` is defined. Clang defines both for Android
  targets in its default GNU mode, so the probe runs on the phone as on the boards; on AArch64 its word is the valid
  instruction `ands x16, x10, #0x100000001` (Section 158.10), so no SIGILL is raised and the former handler comes back
  at once. In the app's process ART's signal-chaining library (libsigchain) supplies `signal` and `sigaction` to the
  libraries the app loads, so the probe's handler passes through it; how the two meet has not been tried. The probe
  could be skipped on `__aarch64__`, the one-line edit that the user declined for the boards in Section 158.10, which
  the app's case may reopen.
- The cycle counter. With `HAVE_ARMV8_CNTVCT_EL0` FFTW times its trial plans by reading the register `CNTVCT_EL0`
  (`kernel/cycle.h`), an instruction, not a system call, so Android's filter of system calls has no part in it, and
  Linux lets user programs read the virtual counter by default (Section 158.4). FFTW's `kernel/timer.c` runs a trial
  plan in a loop that doubles its count until the shortest of 8 repeats lasts at least 100 ticks (`TIME_REPEAT` 8,
  `TIME_MIN` 100.0), and stops repeating after two seconds (`FFTW_TIME_LIMIT` 2.0), so a counter that ticks more
  slowly than the processor only lengthens the loops.
- The system calls. FFTW's calls on the C library, memory allocation, `signal`, `setjmp` and `longjmp` for the probe,
  `clock_gettime` or `gettimeofday`, the standard input and output of the wisdom file and the mathematical functions,
  rest on system calls that Android allows apps: the app list forbids the calls that set user and group ids, set or
  adjust the clock (`adjtimex`, `clock_adjtime`, `clock_settime`, `settimeofday`), `acct`, `syslog`, `chroot`, the
  loading of kernel modules, `mount` and `umount2`, `swapon` and `swapoff`, the setting of host and domain names and
  `reboot`, and the common list `swapon` and `swapoff` [AD50]. The scan of Section 159.27 (`seccomp_scan.py`) over the
  APK's libraries would confirm it once FFTW is built in.
- The wisdom. The app gives its programs `HOME` as `files/home` (`AppFiles.java`, `environment()`), so
  `fft_default_wisdom_path("engine")` names `files/home/.cache/soundcard-engine/fftw-wisdom.txt`, the file that the
  engine and the gateway both read; from adb's shell it is under the `HOME` that the run scripts set. Nothing would
  measure it on the phone: on the computers the launcher and the start scripts run `fft_wisdom` (Section 98), and the
  app has no such step, so every plan would be estimated, and the engine would say so once for each length on the
  console. On the MT6878 chart measured plans run from $8.0/8.0 = 1.00$ (4k) to $6.0/5.1 = 1.18$ (64k) times as fast as
  estimated ones. Measuring on the phone would take the app running `fft_wisdom`, as a fourth library or as an export
  of `libengine.so`, at the first start or on request; on a phone, where Android moves a thread between cores of
  different kinds and clocks, a plan measured on one kind of core is not necessarily the fastest on another, an effect
  not checked.

**What the GitHub builds of FFTW for Android do.** Six were read, from their build scripts and configuration files.

- Lauszus/fftw3-android (<https://github.com/Lauszus/fftw3-android>: `README.md`, `build.sh`, `jni/fftw3/Android.mk`,
  `jni/fftw3/config.h`), the one the user pointed to (2018, based on sfomra/FFTW3_MOD-for-Android), keeps FFTW 3.3.5's
  sources in the repository and compiles them with `ndk-build` from an `Android.mk` that lists only the scalar folders
  (the API, `dft` with its scalar codelets, the kernel, libbench2, `rdft` with its scalar codelets, and `reodft`), into
  one static `libfftw3.a` for each ABI, which an app's `Android.mk` takes as a prebuilt static library. One `config.h`,
  written by FFTW's configure for 32-bit ARM (`FFTW_CC` "arm-eabi-gcc -std=gnu99 -nostdlib", and `SIZEOF_LONG`,
  `SIZEOF_SIZE_T` and `SIZEOF_PTRDIFF_T` 4), serves every ABI, so on arm64, where those types have 8 bytes, its sizes
  are wrong; whether FFTW's code depends on them there was not checked. It transforms doubles (single precision by
  adding `FFTW_SINGLE` to `config.h`), has no NEON, since neither the SIMD folders nor `neon.c` are in it, and no cycle
  counter, so its measured plans fall back to estimates.
- nova-video-player/aos-fftw3-android-builder (<https://github.com/nova-video-player/aos-fftw3-android-builder>,
  `build.sh`, 2025) runs FFTW 3.3.10's own CMake build with the NDK's toolchain file for arm64-v8a at API 24, after
  raising FFTW's minimum CMake version with `sed`, where the program's dependency script passes
  `CMAKE_POLICY_VERSION_MINIMUM`; it builds double precision, scalar.
- EmbeddedFrime/fftw-android-toolchain (<https://github.com/EmbeddedFrime/fftw-android-toolchain>, `build.sh`, 2026)
  runs FFTW 3.3.11's CMake build with NDK r27d's toolchain file, static, and passes `-DENABLE_NEON=ON`, an option that
  FFTW's CMake build does not have (Section 158.8), so CMake ignores it and the library is scalar; its
  `-DISABLE_FORTRAN=ON` also lacks the D of `DISABLE_FORTRAN`.
- ErDong-Sir/fftw3-3.3.10-forAndroid (<https://github.com/ErDong-Sir/fftw3-3.3.10-forAndroid>, `build.sh`, 2025) runs
  FFTW's configure with NDK r27d's clang for `aarch64-linux-android` or 32-bit ARM, with `--enable-float
  --enable-neon`: NEON in single precision.
- spxnn/fftw-build (<https://github.com/spxnn/fftw-build>, `build/fftw_android.sh`, 2019, NDK r9b) and
  ylx-lance/fftw3_for_android (<https://github.com/ylx-lance/fftw3_for_android>, `build_arm.sh`, 2018) run configure for
  32-bit ARM with `--enable-float --enable-neon`, single precision being the only one in which NEON computes on 32-bit
  ARM.

None of them builds FFTW for arm64 in double precision with NEON, and none turns on the cycle counter: the builds in
double precision are scalar, and the builds with NEON are single precision. They do show that FFTW 3.3.x compiles for
Android with `ndk-build`, with FFTW's configure and with its CMake build; the dependency script's patched CMake build
would give what none of them gives. More repositories turned up in the search and were not read further:
hekai/fftw_android, aniline/fftw-android-jni, Jman420/fftw_for_android, AgainstEntropy/fftw3-android (FFTW 3.3.10 with
`ndk-build`) and tzhazuma/octave-android.

**Section 158's other candidates on the phone.**

- PFFFT would come in as Section 158.5 describes it for the boards (Figure 470): a branch of `fft.cpp` with the
  repacking and the inverse's scratch (Section 158.6, item 3), pocketfft for the lengths it does not transform, and the
  source vendored at a tag. The NDK's clang compiles its NEON code with no flag, since NEON is part of arm64-v8a, and
  its own chart above was made on an Android 16 phone, so it builds and runs there; it is the fastest in that chart. It
  has no wisdom, counter or probe. Its tuned setup chooses its thresholds by the processor's implementer and part
  (`pffft_new_setup_tuned`, Section 158.5); how it reads them on Android, and what a phone's cores of different kinds do
  to it, were not checked.
- SLEEF's DFT needs a cross-build for Android, and SLEEF's cross-build needs a native build of its code generators
  first, a way that its documentation says will be removed (Section 158.5); its arrays come from `Sleef_malloc`, and its
  threads would be turned off (`SLEEF_MODE_NO_MT`). It is the hardest of the candidates on Android.
- ducc0's FFT would bring C++20 headers and `threading.cc`, compiled with the NDK's clang and libc++; whether its
  threading code builds against bionic was not checked, and it has published no AArch64 figures.
- Arm's Performance Libraries are offered for Windows 11 on Arm, macOS on Apple silicon and Linux on AArch64, the last
  for distributions such as Ubuntu, RHEL, SLES and Amazon Linux (<https://learn.arm.com/install-guides/armpl/>); there
  is no build for Android, so they cannot serve the phone.
- RustFFT and zldsp_fft (Section 158.2) would bring Rust's Android target or Google Highway into the build, with no
  published double-precision AArch64 figures; and the FFT libraries common on Android, Ne10, the Arm Compute Library's
  FFT, FFTS, muFFT and meow_fft, transform single precision or fixed point only (Section 158.2), short of `fft.h`'s
  contract.

**The licences, which the user decided the web pages carry.** FFTW is GPL-2.0-or-later, so an APK with it is
distributed under the GPL, as the computers' packages with FFTW are (Section 73; Section 158.5). The APK carries no
licence today: `build_apk.sh` packs the classes, the manifest, the pages, the bridge and the programs' libraries, while
the `licenses/` folder that the top `CMakeLists.txt` installs into the computers' packages (the program's own licence
and every component's: pocketfft's, CivetWeb's, yyjson's, the fonts', and FFTW's where it is linked) stays behind,
though the APK's libraries and pages contain those components. The user decided that the web pages carry the licences,
probably as text that the gateway serves, which covers the APK and the computers' packages alike, since every package
ships the pages. Left to settle when it is built: where the texts live, in `frontend/web` itself or copied there by the
builds, from where the APK's assets and the packages take them; whether the pages list the licences of the components
that a build contains (FFTW only where it is linked, HDF5 and zlib only on the computers) or one fixed list; and the
pointer to the program's source that the GPL asks of a binary beside its notice, which the same page could carry.

**The choices for the user.**

1. The phone's transform, each case with what follows:
   - (a) FFTW with NEON, through the dependency script's patched CMake build in a mode for Android: no code in
     `fft.cpp`, the GPL as on the computers, and 1.38 to 1.76 times pocketfft's speed with estimated plans in the
     published phone chart.
   - (b) PFFFT with pocketfft for the other lengths: the branch of Section 158.5, a BSD notice, and 1.98 to 2.85 times
     pocketfft's speed in that chart.
   - (c) pocketfft as now, until a measurement on the phone shows that the transforms matter there.
2. With FFTW, the plans: (a) estimated only, nothing measured on the phone; (b) measured by the app (`fft_wisdom` as a
   fourth library or an export of `libengine.so`, at the first start or on request), up to 1.18 times faster than the
   estimated ones at 64k in that chart; or (c) measured from adb's shell for the trials only.
3. With FFTW, the probe: as upstream has it (Section 158.10), or skipped on `__aarch64__`, where in the app it runs
   beside ART's signal chaining.
4. Measurements, when the user asks for them: `fft_checks` on the test phone for correctness (every kind of length,
   arrays offset by one double, output on input, the wisdom file), a timing of the transforms at the pages' lengths
   beside pocketfft, and a profile of the engine on the phone for the transforms' share of its time.
