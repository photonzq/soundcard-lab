### 159.41 HDF5 on Android: a cross-build of the same static HDF5 and zlib and three build settings, since HDF5 1.14.6 cross-compiles and the code and the pages need no change

The user asked what it takes to bring HDF5 into the Android build. HDF5 serves two features of the gateway: a
recording's export to `.h5` (`record_hdf5.cpp`, called from `record.cpp`) and the Files page's snapshots in HDF5
(`files_data.cpp`). The Android preset builds the gateway with `GATEWAY_HDF5` off (Section 159.11), and the pages
already hide both where the gateway reports no HDF5 (`files.js` from `hdf5` in the files' settings, `record.js` from
the recorder's `hdf5`), so the phone shows neither today and would show both once the gateway links HDF5. This
subsection sets out what the build needs, what HDF5 does at run time in the app, and the choices for the user. It rests
on the program's build files and on HDF5 1.14.6's source on the Linux test computer; nothing was built or run.

**HDF5 1.14.6 cross-compiles.** Earlier versions of HDF5 ran programs at build time to learn the target's types
(`H5detect`), which a cross-build cannot do. In 1.14.6 that program is gone: the floating-point types are worked out by
the library when it starts (`src/H5Tinit_float.c`). Its configuration's two tests that run code are skipped when CMake
cross-compiles (`if (NOT CMAKE_CROSSCOMPILING)` in `config/cmake/ConfigureChecks.cmake`, lines 696 and 805): the
precision check then reports no extended precision, which concerns HDF5's Fortran interface, and the five conversion
tests of `long double` take their defaults (lines 861 to 893: the two "special" conversions false, the two accuracy
tests true, the POWER9 workaround false), the answers of ordinary IEEE processors. The program writes `float` and
`double` data and no `long double`. The other checks compile only, which a cross-build can do.

**What the build takes.**

- A dependency build for Android. `packaging/build_deps_linux.sh` builds zlib 1.3.1 and HDF5 1.14.6 static, HDF5's C
  library alone with the deflate filter, and scrubs the build computer's folders from `H5build_settings.c`
  (`scrub_build_settings.cmake`). The same two builds with the NDK's toolchain file and the Android presets' settings
  (`ANDROID_ABI=arm64-v8a`, `ANDROID_PLATFORM=android-28`), into an install folder of their own, would give the phone's
  libraries; as for FFTW (Section 159.30), that is a mode of the script for Android or a script beside it, since the
  script picks its options by the processor it runs on. The NDK offers the system's zlib as well (`libz.so` among the
  libraries an app may link for API 28), which HDF5 could take instead of a zlib of its own (choice 2).
- Three settings in the gateway's Android preset: `GATEWAY_HDF5` and `GATEWAY_HDF5_STATIC` on, with
  `GATEWAY_ZLIB_STATIC` for a zlib of the program's own, and HDF5's package found by `HDF5_DIR`, the folder of
  `hdf5-config.cmake`: the NDK's toolchain file keeps the search for packages under the cross-build's root paths
  (Section 159.30), so `HDF5_ROOT` alone would not find an install folder in the home directory. A preset value of
  `GATEWAY_HDF5` set explicitly reaches build folders configured before, as `SCM_MDNS` did (3b192ba4).
- The licences: `android/build_apk.sh` passes `-DWITH_HDF5=ON` to `packaging/web_licenses.cmake`, which then adds
  HDF5's two licence files, BSD-style, and zlib's to the pages' licences (Section 159.39).
- The size: the static `libhdf5.a` of the Linux build is 9.4 MB and its zlib 0.15 MB, as archives; how much of it
  `libgateway.so` takes in, and so the APK's growth, was not measured. `librecorder.so` links `gateway_lib` as well,
  and takes HDF5's code only if its own code reaches the exports.

**What HDF5 does at run time in the app.** HDF5's core sets no signal handler (the only file that mentions signals,
`H5TS.c`, signals condition variables, and its thread-safe build is not used), so it does not meet ART's signal
chaining as FFTW's NEON probe would (Section 159.30). Its file driver uses `open`, `pread`, `pwrite`, `ftruncate` and
`flock`; file locking is on by default and ignored where a file system does not support it
(`HDF5_USE_FILE_LOCKING` and `HDF5_IGNORE_DISABLED_FILE_LOCKS`, both on, `ConfigureChecks.cmake` lines 527 and 535),
and the app's own storage supports it. None of these calls is on Android's seccomp blocklist for apps (Section 159.30
lists it); the scan of Section 159.27 over the APK's libraries would confirm it once HDF5 is linked.

**The checks.** The Android build without a warning and the APK; the seccomp scan; the gateway's check programs that
touch the HDF5 exports, run on the phone from adb's shell as the others are (Section 159.19); and a recording and a
snapshot exported to HDF5 on the phone, opened on a computer with `h5py` against the same export from the Linux
gateway.

**The choices for the user.**

1. HDF5 on the phone: (a) brought in as above, with no change to the code or the pages; or (b) left out, the phone
   exporting raw, WAV and RF64 recordings and CSV snapshots, and HDF5 made from them on a computer.
2. HDF5's zlib: (a) zlib 1.3.1 built with it, as on the computers, the same version on every phone; or (b) the
   system's `libz.so` from the NDK, one build fewer and nothing to ship, its version that of each phone's Android
   (the deflate stream that HDF5 writes is standard either way).
