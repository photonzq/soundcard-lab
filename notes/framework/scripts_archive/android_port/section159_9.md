### 159.9 The port's code: three programs as today, an AAudio backend, the shared memory handed over, and a small app

The user decided against the probe of Section 159.8: the port starts directly, on the branch `android-port`, since
interruptions and battery drain show only in trials of the real code, and a probe's readings would describe the test
phone rather than the program. The items of 159.8 serve as the checklist of those trials. This subsection lays out the
code: what is new, what changes, the order of the work, and the choices that are the user's before it starts.

**The process model, reconsidered.** Section 159.3 called one process the smallest change. A closer look at the code
says otherwise. The engine's `main` keeps its state in 63 file-scope statics and stops on SIGINT or SIGTERM through
`plat_init`; the gateway blocks both signals in every thread and takes them on a thread of its own (`stop_on_signals`
in `gateway/src/main.cpp`); and the gateway starts the recorder as a program of its own beside its executable, with its
output in the recording's log and in a session of its own, and watches it with `waitpid` (`gateway/src/record.cpp`). In
one process every program would need a stop call in place of its signals, a second run would meet the statics of the
first, and the recorder would become a thread with a log of its own; keeping the three programs as programs leaves all
of that as it is. Three ways remain:

- **Three programs, as today.** The engine, the gateway and the recorder are built as executables for arm64-v8a and
  shipped in the app's native library folder under names that Android installs there (`libengine.so`,
  `libgateway.so`, `librecorder.so`), with that folder unpacked on installation. The service starts the engine and
  the gateway; the gateway starts the recorder as it does now, under its Android file name; Stop sends each program
  SIGTERM, on which both stop today. The shared memory passes by descriptor through the engine's socket (Section
  159.3). Running programs from the library folder is a common practice that no Google page endorses [AD24]: the one
  dependency outside Android's documentation.
- **Each program as a service in a process of its own.** The app declares a service per program, each in an Android
  process of its own, which loads the program and calls its `main` on a thread; a signal to that process stops it as
  today, and the shared memory passes as above. The recorder, though, can no longer be started with `posix_spawn`: the
  gateway asks the app to start it, which takes glue in Java and in the gateway. Only documented mechanisms are used.
- **One process with threads.** Documented as well, at the costs above.

The first is the one recommended for the port: it changes the least of code that works today and keeps each program's
stop and crash apart. The descriptor broker is the same code in the first two, so a move from the first to the second,
should Android stop running programs from the library folder, keeps it.

**What is new and what changes.**

```
android/                              new: the app and its build
  AndroidManifest.xml                 permissions, the activity, the service (microphone, mediaPlayback)
  java/.../MainActivity.java          Start, Stop, the console, the pages' address, a box for the screen
  java/.../EngineService.java         the foreground service: unpacks the pages, starts and stops the programs,
                                      reads their output into the console
  res/                                the layout, the strings, the icon
  build_apk.sh                        the APK from the built programs and the Java sources
engine/src/aaudio_stream.h, .cpp      new: the backend behind audio.h, AAudio, the default devices first
engine/src/audio.h                    an __ANDROID__ branch to aaudio_stream.h
engine/src/shm_android.cpp            new: ASharedMemory objects, the engine's socket in the abstract namespace
                                      with peer-credential checks, the clients' request for a descriptor
engine/src/engine_dir.cpp             the directory through the socket on Android
engine/src/platform_posix.cpp         small changes (no separate librt; the rest as on Linux)
engine/src/crash_report.cpp           backtrace() from API 33, the NDK's unwinder below it
engine/CMakeLists.txt                 an ANDROID branch: engine_android and the engine program
engine/CMakePresets.json              android-arm64-release, on the NDK's CMake toolchain file
gateway/CMakeLists.txt                on Android shm_android.cpp in ENGINE_SHARED, SCM_MDNS and HDF5 off
gateway/CMakePresets.json             android-arm64-release
gateway/src/record.cpp                the recorder's file name on Android
build_android.sh                      new: the three programs with the NDK, then the APK
```

Not built for Android: the launcher, which the service replaces; the tools that `tool_run_posix.cpp` runs; the ALSA
and Windows backends. The service sets `HOME` and the `XDG_` variables of the programs' environment to the app's own
folders, so that the gateway's folders (`record_files.cpp`) and the engine's FFT wisdom (`fft.cpp`) work as on Linux
without a change, and passes the pages' folder with `--web`.

**The backend.** It keeps the engine's own capture, render and duplex loops, as the ALSA backend does: each loop reads
or writes its AAudio stream blocking, with a timeout, and hands each packet to the ingest with the stream's frame
position and the time of AAudio's time stamp on CLOCK_MONOTONIC, in 100 ns [AD8]. The exclusive mode asks AAudio for
an exclusive stream and reports the mode granted. The device list starts with the default input and output, and lists
devices through Java's AudioManager later. AAudio's data callback stays the alternative, should trials show gaps in the
engine's own loops.

**The build.** The NDK's CMake toolchain file, through the presets above, builds the three programs as
position-independent executables for arm64-v8a, with pocketfft and without HDF5, zlib-ng or FFTW at first, on the Linux test computer.
The APK comes either from Android's Gradle build, the usual way, or from a script that compiles the two Java classes
with the JDK, converts them with d8, links the manifest and the resources with aapt2, adds the three programs under
`lib/arm64-v8a`, and aligns and signs the package; the script needs nothing beyond the NDK, the platform and the build
tools on the Linux test computer.

**The order of the work.**

1. The three programs built for the phone, with the engine's and the gateway's checks that need no device run over
   adb.
2. The backend, with the engine on the phone's default devices, started from the shell if the shell may capture, or
   from the app.
3. The descriptor broker, with the gateway attached to the engine and the pages opened from the computer.
4. The app: Start, Stop, the console, the service, and the recorder.
5. The trials, with the list of Section 159.8: interruptions, the battery, long runs.

**The user's choices before the work starts.**

- The process model, three programs recommended.
- The APK's build, Gradle or the script; the script is recommended, since it needs nothing beyond the setup of the Linux test computer.
- The lowest Android version. API 28 is the floor for `posix_spawn`, with which the gateway starts the recorder
  [AD21]; API 29 adds the effects attached to a capture and the flag of a silenced one [AD12]; a higher floor removes
  fallbacks such as the backtrace before API 33.
- The app's package name, which also names the engine's socket in the abstract namespace.
