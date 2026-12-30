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
  (`android/jni/scm_bridge.cpp`). None of the failures that the guide lists can then happen: an exception raised in
  one library and left uncaught in the other, memory allocated in one and freed in the other, or `std::cout` buffered
  twice. A `libscmfft.so` would add a third library with a runtime of its own to the engine's and the gateway's
  processes, again across C functions alone (`fft.h`), with its runtime's names hidden. The guide's alternative,
  `libc++_shared.so`, is 1.42 MB stripped and 0.46 MB compressed by gzip in NDK r30, against the 83.5 kB of runtime
  the bridge carries; how much each program's library carries was not measured. This is left as it is, and recorded
  for the user.
- **The cases for the user.**
  - *A, as now.* The layer stays linked into the engine's and the gateway's libraries on Android, and another FFT
    library means building both programs again. Nothing changes.
  - *B, `libscmfft.so` in the APK.* About 147 kB less unpacked, about 1 % of the libraries; one build of the programs
    serves any FFT library behind `fft.h`, chosen when the APK is packed. It needs the import between the two builds,
    the run path for the programs run from adb, and the changes to the APK and its checks above.

  B is worth its work if more than one FFT library is to be offered on Android, such as an FFTW build under the GPL
  beside the BSD-style one. With PFFFT alone it saves about 1 %.
