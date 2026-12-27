### 159.43 HDF5 in the Android build, as the user chose: the static HDF5 1.14.6 cross-built with Android's own zlib, and the gateway's Android preset linking it

The user chose both cases of Section 159.41: HDF5 brought into the Android build (1 a), and its deflate filter on
Android's own zlib (2 b), the `libz.so` that every phone has, so that no zlib is built or shipped. This subsection
records what was built (71269f7a) and how it was checked; nothing of it has run on the phone yet.

**What was built.**

- `packaging/build_deps_android.sh`, new, builds HDF5 1.14.6 from the archive and checksum of `build_deps_linux.sh`,
  with its options (the C library alone, static, position-independent, the deflate filter, no embedded build
  information, `H5build_settings.c` scrubbed by `scrub_build_settings.cmake`, the NDK's folder among the prefixes it
  removes), cross-compiled with the NDK's toolchain file for arm64-v8a and API 28, into
  `~/soundcard-deps/install-android/hdf5`. `ZLIB_USE_EXTERNAL=OFF` makes HDF5 look for zlib as a package, and under the
  NDK's toolchain file that finds the sysroot's `libz.so`. The script finds the NDK as `build_android.sh` does and says
  what to install when a tool is missing.
- The gateway's Android preset turns `GATEWAY_HDF5` and `GATEWAY_HDF5_STATIC` on and names HDF5's package by
  `HDF5_DIR` (`$env{HOME}/soundcard-deps/install-android/hdf5/cmake`), since the NDK's toolchain file keeps the search
  for packages under its root paths (Section 159.30). `GATEWAY_ZLIB_STATIC` stays off, so the gateway's CMake finds
  zlib for HDF5's link interface (`ZLIB::ZLIB`) as the system's library.
- `build_android.sh` checks for `hdf5-config.cmake` there before it configures, and says to run
  `packaging/build_deps_android.sh` once when it is missing; its comment says that HDF5 is in.
- The code and the pages are unchanged: the gateway reports HDF5 available, and the pages show the recording's `.h5`
  export and the Files page's HDF5 snapshots as on the computers (Section 159.41).
- The pages' licences list HDF5's once `android/build_apk.sh` passes `-DWITH_HDF5=ON` to
  `packaging/web_licenses.cmake`; that file is the app session's, and the one word is left to it, or to this session
  with its agreement. With Android's zlib, no zlib is shipped, and zlib's licence is not needed.

**The checks.** On the Linux test computer, HEAD with only these files taken from the worktree, in a HOME of its own,
with HDF5's archive copied from the dependency folder that `build_deps_linux.sh` had filled:

- `build_deps_android.sh` configured HDF5 for the cross-build and built and installed it (`libhdf5.a`, 38.8 MB as an
  archive with its debug information); its compiler printed 7 warnings in HDF5's own sources (`strtok` deprecated in
  `H5FDonion.c`, enumeration arithmetic in `H5MF.c`), none in the program's; the scrubbed `H5build_settings.c` holds no
  folder of the computer.
- `build_android.sh --checks`: the gateway's configuration found "static (hdf5-static)" and zlib at the NDK's
  `sysroot/usr/lib/aarch64-linux-android/28/libz.so`; no compiler warning in the program; `libgateway.so` and the
  gateway program need `libz.so` beside `libm`, `libdl`, `libandroid` and `libc`, all the system's own.
- Size: `libgateway.so` grew from 60.0 MB to 76.9 MB unstripped, with its debug information, and to 21.1 MB deflated in
  the APK; `librecorder.so` is unchanged, since its code does not reach the exports; the APK grew from 22.9 MB to
  28.2 MB.
- `seccomp_scan.py` over the APK's four libraries: no imported function makes a forbidden call; HDF5 brings in, among
  others, `flock`, `getrusage`, `uname` and zlib's `inflate` functions, none on the blocklist.

**Left for the phone.** The gateway's check programs that touch the HDF5 exports (built with `--checks`), a recording
and a snapshot exported to HDF5 and opened on a computer with `h5py` beside the Linux gateway's export, and the pages'
two HDF5 choices seen in the app.
