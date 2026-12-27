### 159.10 The user's choices: each program a service in a process of its own, the APK by a script, Android 9 as the floor

Of the ways of Section 159.9 the user chose each program as a service in a process of its own, the plain script for
the APK, and API 28, Android 9, as the lowest version. This subsection records what each choice changes in the code of
159.9.

**Each program a service in a process of its own.** The app declares three services, for the engine, the gateway and
the recorder, each in an Android process of its own. Each program becomes a shared library that its service loads, and
its `main` stays as it is under another name, called on a thread of that process with the arguments the service
builds. A process per program keeps what 159.9 meant to keep. Each program's statics belong to its own process, which
starts afresh for each run, since Stop ends each service and its process. The engine's and the gateway's stop on
SIGTERM works as today, since a signal reaches only the process it is sent to. And a crash ends one program. What it
changes:

- **The processes' rank.** The engine's service is the foreground service of Section 159.7, which ranks its process
  among the visible ones; the gateway's and the recorder's services are bound to it, so their processes rank at least
  as high as the engine's, the rule Android applies to a process that hosts a service another binds [AD40].
- **The recorder started through the app.** A program that the gateway started with `posix_spawn` would not be one of
  the app's services, so on Android `record.cpp` asks its service, through a call that JNI sets up, to start the
  recorder's service with the arguments it builds today and the recording's log. That service runs the recorder in its
  own process with its standard output and error in the log, as `posix_spawn` arranges now, and reports the process's
  id back. The recorder's stop stays as it is: the gateway sends SIGTERM to a process registered as a recorder
  (`record_files.h`), which the kernel allows between processes of one app [AD16]. The recorder's end, though, is no
  longer that of the gateway's child: on Android the gateway follows the recorder's process by its id
  (`process_alive`), and the exit code comes from the recorder's service instead of `waitpid`.
- **The console.** Each service reads its program's standard output and error through a pipe and passes the lines to
  the activity, which shows the three programs' lines in one console.
- **The files.** Beside those of 159.9: `GatewayService.java` and `RecorderService.java` next to `EngineService.java`;
  a small JNI library for the calls between Java and the programs (start, stop, and the gateway's call to start a
  recorder); an entry function beside the `main` of `engine_main.cpp`, of the gateway's `main.cpp` and of
  `recorder_main.cpp`; and in `record.cpp` and `record_files.cpp` the Android ways to start the recorder and to follow
  its end. Each program is built as a shared library, not an executable, so that nothing runs from the native library
  folder as a program, and the dependency that 159.9 flagged is gone.

**The APK by a script.** `android/build_apk.sh` compiles the Java classes with the JDK, converts them with d8, links
the manifest and the resources with aapt2, adds the native libraries under `lib/arm64-v8a`, aligns the package and
signs it with a debug key. It needs nothing on the Linux test computer beyond the JDK, the NDK, the platform and the build tools, and
no Gradle files enter the repository.

**Android 9, API 28, as the floor.** The app declares API 28 as its lowest version and takes later calls only where the
phone has them: the effects attached to a capture and the flag of a silenced one from API 29 [AD12], `backtrace()` from
API 33 [AD21], with the NDK's unwinder walking the stack below it, and the hardware's rate from API 34 [AD8]. AAudio and
`ASharedMemory` come from API 26 [AD1, AD22], within the floor. The foreground services' types are declared in the
manifest, as Android 14 requires [AD25]. The target version, the newest platform that the Linux test computer builds against, is
API 36 unless the user sets another.
