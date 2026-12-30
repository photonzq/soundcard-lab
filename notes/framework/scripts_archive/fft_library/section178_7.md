### 178.7 The FFT library on Android as well: possible, small in size, and a swap made when the APK is packed

The user asked why Section 178.4 keeps the FFT layer linked into the Android build, when it could be a shared library
there too and would let FFT libraries under other licences be swapped in. That sentence of 178.4 ("The Android build,
which has no FFTW, keeps the layer linked in") was a judgment of size, not a limit: the library works on Android as it
does on Linux. What it would gain there and what it would take are these.

- **Nothing in Android prevents it.** The app already loads each program as a shared library (`libengine.so`,
  `libgateway.so` and `librecorder.so`), which its JNI bridge opens with `dlopen` in the program's service process
  (Section 159.10). A program library that names `libscmfft.so` as a needed library has it found by Android's dynamic
  linker in the app's own library folder, which the linker has searched since API level 18 ("Android changes for NDK
  developers", in bionic's sources, section "Changes to library dependency resolution",
  https://android.googlesource.com/platform/bionic/+/main/android-changes-for-ndk-developers.md); the app's floor is
  API 28 (Section 159.10). The library would be built as on Linux, `fft.h`'s functions visible and everything else
  hidden, with `--exclude-libs,ALL`, which `engine/CMakeLists.txt` already gives it on every system but Windows.
- **What it saves on the phone is small.** In the trial APK of version 1972+3e8ceef9 on the Linux test computer, the
  libraries as built (their symbols' sizes, by `llvm-nm` of NDK r30) hold this FFT code: `libengine.so` 230.5 kB and
  `libgateway.so` 230.7 kB, each of them pocketfft's float and double transforms (208.7 kB), PFFFT (17.9 kB) and the
  layer itself (3.9 and 4.1 kB), and `librecorder.so` none. A library would hold it once, but would bring the C++
  runtime and the unwinder that a library linked with the static runtime carries. In the app's bridge,
  `libscmbridge.so`, built the same way, these take 62.7 kB and 20.8 kB, 83.5 kB together, beside 5.7 kB of its own
  code. The saving is then about $230.5 + 230.7 - (230.6 + 83.5) = 147.1$ kB unpacked, where 230.6 kB is one copy of
  the FFT code. The four libraries in that APK take 14.4 MB unpacked and the APK 6.72 MB, so the saving is about 1 % of
  the libraries. On Windows and Linux the same step removed 4.4 MB, since each copy there was FFTW's 2.15 MB (Section
  178.6). The library's runtime is estimated from the bridge's, not measured on a built `libscmfft.so`.
- **The licence follows what the APK carries, not how it is linked.** The APK carries PFFFT (a BSD-style licence) and
  pocketfft (BSD-3) and nothing under the GPL (Sections 159.36 and 159.47). An APK that carried FFTW would be under the
  GPL whether FFTW were linked into the programs or into a library beside them, as a desktop package would (Section
  178.5). The shared library therefore does not change which licence applies; it changes what has to be built again to
  change it. With it, `build_apk.sh` could pack whichever `libscmfft.so` it is given, built once for each FFT library,
  without building the engine and the gateway again. Without it, each FFT library is a build of both programs
  (`build_android.sh` with the other option). The choice is also the APK builder's, not the phone's user's: Android
  installs the libraries from the signed APK into the app's install folder, which the app's own process cannot write,
  so a library cannot be replaced on the phone as `scmfft.dll` or `libscmfft.so` can be in an unpacked desktop package.
- **FFTW on the phone would need more than the library.** Its `fft_backend_measures` would be true, and the app has
  no launcher process to measure before the engine starts: the measurement would move into the engine's service,
  before it starts the engine, on a thread whose stop ends that service's process, as the launcher's stop ends its own
  (Section 178.6). And Section 159.30 found that FFTW for the phone needs a cross-build of the patched FFTW with its
  NEON options, since none of the GitHub builds of FFTW for Android has NEON in double precision. Neither applies to
  PFFFT, or to another library that makes its plans at once.
- **What it would take.**
  1. *The build.* Android's engine and gateway are two CMake builds: `build_android.sh` configures `engine/` and
     `gateway/`, each with its preset `android-arm64-release`. The gateway's side of `SCM_FFT_SHARED`, though, takes
     the engine's target within one build (Section 178.6) and stops otherwise. The gateway would import the library
     that the engine's build made, from the engine's build folder, which `build_android.sh` already builds first. Such
     an import of a library built apart is also what a library of another FFT behind `fft.h` needs, on every system.
  2. *The programs run from adb's shell*, which the Android build makes beside the libraries for the trials, would
     find the library through a run path. Android's linker reads one from API level 24, with `${ORIGIN}` rewritten to
     the folder that holds the program (the same document, section "DT_RUNPATH support (Available in API level >=
     24)").
  3. *The APK.* `build_apk.sh` would pack `libscmfft.so` with the others, stripped as they are, and keep its symbols
     beside the APK; the list of libraries that it prints, and the checks that read that list, would take one more.
  4. *The C++ runtime*, which is a question of its own, below.
- **The C++ runtime, a question of its own.** The NDK's guide allows the static C++ runtime "if you have one and only
  one shared library in your application", calls an application's behaviour undefined otherwise, and recommends
  `libc++_shared.so` for an application with several ("C++ library support", sections "Static runtimes", "Shared
  runtimes" and "One STL per app", https://developer.android.com/ndk/guides/cpp-support). The app already has four
  libraries that each link libc++: the three programs' (the NDK's default with CMake, Section 159.11) and the bridge
  (`-static-libstdc++` in `build_apk.sh`). In each service's process the bridge meets one program's library, across C
  functions only: the entry `int (*)(int, char**)`, the stop `void (*)()` and the reports in C types
  (`android/jni/scm_bridge.cpp`). None of the failures that the guide lists can then happen: an exception raised in one
  library and left uncaught in the other, memory allocated in one and freed in the other, or `std::cout` buffered twice.
  A `libscmfft.so` would add a third library with a runtime of its own to the engine's and the gateway's processes,
  again across C functions alone (`fft.h`), with its runtime's names hidden. The guide's alternative,
  `libc++_shared.so`, is 1.42 MB stripped and 0.46 MB compressed by gzip in NDK r30. The APK would have to carry it,
  since Android offers an app no C++ runtime of its own to link against. The NDK's guide says that "libc++ is not a
  system library" and that `libc++_shared.so` "must be included in your app" (section "libc++"), and that "the libc++
  used by the NDK is not the same as the one that's part of the OS" (section "Shared runtimes"); the system's
  `libstdc++.so` holds only `new` and `delete` (section "C++ runtime libraries"). The libc++ inside Android is no NDK
  library: the NDK's list of the system's libraries for apps names none for C++ ("Native APIs", section "C++ library",
  https://developer.android.com/ndk/guides/stable_apis), and from API level 24 Android's linker refuses an app's library
  that names a platform library outside that list, whether by `DT_NEEDED`, `dlopen` or `System.loadLibrary` (bionic's
  document, section "Private API (Enforced for API level >= 24)"). The NDK's libc++ also names its classes in a
  namespace of its own, `std::__ndk1`: 581 of `libengine.so`'s symbols and none in LLVM's default `std::__1` (`llvm-nm`,
  the APK of 1972+3e8ceef9), while the library itself needs only `libandroid.so`, `libdl.so`, `libaaudio.so`, `libm.so`
  and `libc.so` from the phone. With `libc++_shared.so` in the APK, the four libraries and a `libscmfft.so` beside them
  would share one runtime, as the guide asks, but it would not make them smaller. Linked in, the runtime takes 79.3 kB
  of `libengine.so`, 369.8 kB of `libgateway.so`, 367.5 kB of `librecorder.so` and 58.4 kB of the bridge, 874.9 kB
  together, each library holding only the parts it uses, while `libc++_shared.so` holds all of libc++. These are the
  symbols' sizes that `libc++_static.a` and `libc++abi.a` define as code or data of their own, or that
  `libc++_shared.so` exports (`android_runtime_sizes.sh`), with the unwinder, 17.9 to 20.0 kB in each library, counted
  apart. The NDK's runtime therefore adds about $1423.1 - 874.9 = 548.2$ kB unpacked, somewhat less in fact, since the
  runtime's unwind tables in each library, which the symbols' sizes leave out, would go with it. With it, case B would
  save the whole 230.6 kB of one copy of the FFT code, the library bringing no runtime of its own, so that B and this
  runtime together come to about $548.2 - 230.6 = 317.6$ kB more than now. A runtime of the app's own, holding only what
  its libraries use, would be smaller instead, as the user asked next. The NDK ships `libc++_shared.so` already built,
  with all of libc++; a shared library linked from the NDK's `libc++_static.a` and `libc++abi.a` with only the symbols
  that the app's libraries call kept as roots and exported by a version script would hold once what static linking now
  puts into each library. Their union is 369.6 kB of code and data in 2376 symbols, nearly all of it what the gateway
  and the recorder take alike, since they share 2360 of their runtime's names. At most 2103 of those names would be
  exported, 107.6 kB of mangled names and about 50 kB of entries of 24 bytes in the library's table of symbols, fewer
  where only the names that the libraries call are exported. Such a library comes to about 0.37 to 0.53 MB by its
  symbols and that table, against 874.9 kB linked into the four now and 1423.1 kB for the NDK's file: about 0.35 to 0.5
  MB less than now, an estimate from the symbols, since no such library was built. It would have to be made anew in
  every build from what the libraries then call, and checked, since a library that calls a name it lacks fails to load
  on the phone ("cannot locate symbol"): the APK's build would compare each library's undefined symbols with what the
  runtime and the phone's libraries define, and stop on a gap. It could keep the name `libc++_shared.so`, the programs
  linked as with the NDK's runtime and the trimmed file packed in its place, or take a name of its own, the programs
  then linked against it by hand. The NDK's guide describes neither. Most of what the gateway and the recorder take is
  C++'s locales and streams: grouped by their names, the recorder's C++ symbols hold about 259 kB of locale facets and
  69 kB of streams (`android_runtime_sizes.sh`). Six of the gateway's sources use `<fstream>` or `<sstream>`, for 14
  stream objects in all (`calibration.cpp`, `impedance.cpp`, `record.cpp`, `record_hdf5.cpp`, `record_zip.cpp` and
  `ts_params.cpp`), and no source of the engine or the gateway includes `<iostream>`, `<regex>` or `<locale>`. Written
  with C's `stdio` instead, they could take most of that out of the gateway and the recorder with the runtime linked in
  as now, on every system; that was not measured. The runtime is left as it is, and recorded for the user as cases C and
  D.
- **The cases for the user.**
  - *A, as now.* The layer stays linked into the engine's and the gateway's libraries on Android, and another FFT
    library means building both programs again. Nothing changes.
  - *B, `libscmfft.so` in the APK.* About 147 kB less unpacked, about 1 % of the libraries; one build of the programs
    serves any FFT library behind `fft.h`, chosen when the APK is packed. It needs the import between the two builds,
    the run path for the programs run from adb, and the changes to the APK and its checks above.
  - *C, the NDK's shared runtime* (`ANDROID_STL=c++_shared` in the Android presets, the bridge linked to it, and
    `libc++_shared.so` packed by `build_apk.sh`), with A or with B. One runtime for every library of the app, as the
    NDK's guide asks, and B's saving becomes 230.6 kB; about 548 kB more unpacked than now by the symbols' sizes, and
    less than the 0.46 MB of the compressed `libc++_shared.so` more in the APK, about 318 kB more unpacked with B.
  - *D, a runtime of the app's own*, linked from the NDK's static archives with only what the libraries call, made anew
    and checked in every build, with A or with B. One runtime, as in C, of about 0.37 to 0.53 MB: about 0.35 to 0.5 MB
    less than now by the estimate, with B's 230.6 kB on top. It needs the build step that makes and checks the runtime,
    outside what the NDK documents.

  B is worth its work if more than one FFT library is to be offered on Android, such as an FFTW build under the GPL
  beside the BSD-style one. With PFFFT alone it saves about 1 %. C and D are choices of their own: both bring the app in
  line with the NDK's guide, where today only C functions cross between its libraries; C costs about half a megabyte
  unpacked, and D saves about as much at the cost of a build step of its own. Writing the six gateway sources' streams
  with `stdio` is a further way, open in any of the cases and on every system.
