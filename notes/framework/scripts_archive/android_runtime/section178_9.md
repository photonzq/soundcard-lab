### 178.9 On Android, the static C++ runtime hidden saves 2 MB, the FFT library and a trimmed runtime 0.5 MB more

The user asked to try 178.7's cases B and D on Android: the FFT layer as a shared library, `libscmfft.so`, and a shared
C++ runtime of the app's own, trimmed to what its libraries use, and to measure the size. The trial ran on exports of
main c84f14e2 on the Linux test computer, patched by `trial_patch.py` and built by `trial_run.sh` into APKs of version
2014+c84f14e2 (`scripts_archive/android_runtime/`); nothing of it is in the repository's code. Its measurement found a
third case, E, which gives most of the saving with one linker option.

- **The trimmed runtime can be linked from the NDK's own archives.** A shared library exports only the symbols its
  objects give default visibility, and in the NDK r30's static archives 2016 of `libc++_static.a`'s global symbols and
  387 of `libc++abi.a`'s have it, against 878 and 88 hidden (`llvm-readelf`); `libc++_shared.so` exports 2337. Built
  with the NDK's shared runtime (`ANDROID_STL=c++_shared`), the app's five libraries take 131 of those 2337 symbols.
  `trim_cxx_runtime.sh` links a `libc++_shared.so` of its own from the two archives with those 131 as roots (`-u`),
  exported by a version script and the rest removed (`--gc-sections`): 288 kB stripped, against the NDK's 1.42 MB.
  The libraries keep their `DT_NEEDED` on that name and load it in the NDK's place. The script then checks every
  library: each symbol it leaves undefined (weak ones aside) must be defined by a library it names, found among the
  app's libraries or among the NDK's stubs of the system's libraries for API 28; it found none missing.
- **What the measurement found beyond 178.7's estimate: each library exported its static runtime.** Today's libraries
  export libc++'s symbols: 372 in `libengine.so`, 2314 in `libgateway.so`, 1831 in `librecorder.so` and 176 in the
  bridge (`llvm-nm -D`, names in `std::__ndk1` and `__cxa_`), since the static runtime's default-visibility symbols
  are exported by every shared library that links it. An exported symbol is a root for the linker's removal of
  unreachable code, so every part of libc++ that those names reach stays, whether the program calls it or not. That is
  why 178.7's estimate, built from the runtime's symbols the libraries held, came out far below the saving measured
  here; and it is why the locales and the streams stayed in the gateway and the recorder in 178.8: lld's
  `--why-extract` there showed why the archive's members were taken, and being exported is what kept them. Hiding the
  static runtime in each library (`--exclude-libs` of `libc++_static.a`, `libc++abi.a` and `libunwind.a`, case E)
  brings the exports down to 17, 568, 86 and 3, the rest being the programs' own template instantiations, and the
  recorder from 1.70 to 0.83 MB. The locale facets then go from both libraries entirely (258.9 kB in each before, by the
  names of their symbols, as 178.7 grouped them) and the streams nearly (from 68.6 to 1.5 kB in the recorder, from
  80.0 to 17.4 kB in the gateway).
- **The cases measured** (Table 410, Figure 522), the libraries stripped as a release packs them: today's 12.318 MB;
  E alone, 10.336 MB, $12.318 - 10.336 = 1.982$ MB or 16.1 % less, and the APK 0.680 MB smaller; B and E, 10.082 MB,
  2.237 MB or 18.2 % less, the APK 0.844 MB smaller; B and D, 9.835 MB, 2.483 MB or 20.2 % less, the APK 0.983 MB
  smaller. The FFT library adds $10.336 - 10.082 = 0.254$ MB to E's saving, and the trimmed runtime
  $10.082 - 9.835 = 0.247$ MB more. Compressed by gzip, the libraries come to 5.185, 4.616, 4.448 and 4.334 MB.
- **What each case takes.** E: the linker option on Android in the two CMake builds (`add_link_options` in
  `engine/CMakeLists.txt` and `gateway/CMakeLists.txt`) and for the bridge in `build_apk.sh`; each library keeps a
  private copy of what it uses of the runtime, as today. B: `SCM_FFT_SHARED` allowed on Android, the gateway importing
  the engine's `libscmfft.so` from the engine's build folder (`SCM_FFT_LIBRARY`, which `build_android.sh` gives it,
  since Android builds the two as separate CMake projects), and `build_apk.sh` packing it. D: the NDK's shared runtime
  in both Android presets, the bridge linked to it, and `trim_cxx_runtime.sh` in `build_apk.sh`, making the runtime
  and checking every library in every build; the app then has one runtime, as the NDK's guide asks (178.7), made by
  the build in a way the NDK does not document.
- **Not tried on the phone.** The three trial APKs are built and signed, and the check above resolves every symbol of
  case D, but none of them ran on the phone: whether each loads and works there is untested.
- **The computers' packages are not affected.** Their programs are executables, which export nothing, and their FFT
  library is linked with `--exclude-libs,ALL` already (178.6); the exported runtime is particular to shared libraries
  that link the runtime statically, which is the Android build's way.

*Table 410. The Android app's native libraries in the four cases of 178.9, in MB (10^6 bytes), each stripped as a
release packs it (`llvm-strip --strip-all`), their sum and its size compressed by gzip, and the APK's size as the
trial build packed it (debug information stripped, symbol tables kept); from `trial_sizes.sh` on the APKs of version
2014+c84f14e2. B: the FFT layer as `libscmfft.so`; D: a shared C++ runtime of the app's own, trimmed; E: the static
runtime hidden in each library.*

| Library | Today, static runtime | E | B and E | B and D |
|---|---|---|---|---|
| `libengine.so` | 1.182 | 0.951 | 0.669 | 0.641 |
| `libgateway.so` | 9.256 | 8.424 | 8.147 | 7.929 |
| `librecorder.so` | 1.704 | 0.831 | 0.832 | 0.646 |
| `libscmbridge.so` | 0.176 | 0.130 | 0.130 | 0.048 |
| `libscmfft.so` | — | — | 0.304 | 0.283 |
| `libc++_shared.so` | — | — | — | 0.288 |
| All, stripped | 12.318 | 10.336 | 10.082 | 9.835 |
| All, compressed by gzip | 5.185 | 4.616 | 4.448 | 4.334 |
| The APK | 6.390 | 5.710 | 5.546 | 5.407 |

![Figure 522](figures/framework_android_runtime.png)

*Figure 522. The Android app's native libraries in the four cases of 178.9, stripped as a release (Table 410), each bar
split by library, with the APK's size at its end: the static runtime hidden (E) takes most of the 2.5 MB that the FFT
library and a trimmed shared runtime (B and D) take out in all, mostly from the gateway and the recorder. Drawing:
`scripts_archive/android_runtime/fig_android_runtime.py`.*

The cases for the user: E alone, the smallest change, for about four fifths of the saving; B and E, the FFT library
besides; B and D, the most, at the cost of a runtime that the build makes and checks itself. Whichever is chosen, a run
of the app on the phone comes before it goes into the repository's build.
