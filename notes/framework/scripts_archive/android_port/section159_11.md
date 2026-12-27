### 159.11 The first step done: the three programs build for Android as programs and as libraries, with the backend and the broker standing in

The first step of the order of work in Section 159.9 is done as far as it goes without a phone. The engine, the gateway
and the recorder build for arm64-v8a with the NDK on the Linux test computer, each twice: as a program for runs from
adb's shell, and as the shared library that its service will load (Section 159.10). The AAudio backend of step 2 and
the descriptor broker of step 3 are stand-ins, which compile and say why they do nothing yet. Built from a fresh
configuration, check programs included, the tree compiles without a warning, and each of the six outputs needs only
four of Android's own libraries. Nothing has run on a phone yet: the checks over adb wait for the phone, as does every
later step. This subsection records how the build runs, what stands in for the later steps, what changed in code that
Windows and Linux share, what was checked, and what the build leaves to the later steps.

**How the build runs.** `build_android.sh` at the repository's top configures and builds `engine/` and `gateway/` with
the preset `android-arm64-release` that each of them now has. The preset takes the NDK's CMake toolchain file through
the environment variable `ANDROID_NDK_HOME`, the ABI arm64-v8a, the platform android-28 and position-independent code.
The gateway's preset also switches off the mDNS announcement, HDF5 and the path of the pages compiled into the program,
since the service will pass the pages' folder with `--web`. FFTW and zlib-ng stay out, so the transforms are
pocketfft's and the persistence pictures keep the zero-run coding alone. The script finds the NDK in `ANDROID_NDK_HOME`,
or else takes the newest one under `$ANDROID_HOME/ndk`, because a shell that ssh starts for one command does not read
`~/.bashrc`. The option `--checks` adds the engine's diagnostics and the gateway's check programs, and `--fresh`
configures both folders afresh. At its end the script lists the libraries that each output needs from the phone. The
NDK was r30 (30.0.16248370), with clang 21 and LLVM's C++ library libc++ 21, which the NDK links into each output by
default (c++_static).

**What the build gave.** The engine comes to 7.4 MB as a program and 7.8 MB as `libengine.so`, the gateway to 58 and
60 MB, and the recorder to 11 and 13 MB. All six carry debug information, which the NDK's toolchain file adds in
release builds too (`-g` beside `-O3`), and the APK will hold them stripped. Each needs `libc.so`, `libm.so`,
`libdl.so` and `libandroid.so` and nothing else. The NDK's guide to its native APIs lists the first three as its C
library and the fourth as the library of the Android native application APIs, among them the memory functions
[AD34], which hold `ASharedMemory` [AD22].

**What stands in for steps 2 and 3.** The backend's stand-in, `engine/src/aaudio_stream.cpp`, lists no endpoint and
refuses to open a stream, with a sentence saying that AAudio's streams come with the port's second step. The engine
then starts without devices, as it may on every system (Section 62), and reports the duplex mode as not built for this
system. The header `aaudio_stream.h` holds the stream's record as the engine reads it, under the name
`AndroidAudioStream`, since AAudio's own stream type is called `AAudioStream`.

The shared memory, `engine/src/shm_android.cpp`, makes each mapping an `ASharedMemory` region [AD22] and keeps the
region's descriptor in the mapping's handle for the broker to pass on. A process can create mappings and use them, so
the engine runs on its own. Opening a mapping by its name is refused with a sentence, since a region has no name that
another process could open (Section 159.3); and no region outlives the processes that hold it, so the sweep for stale
objects has nothing to remove. A region's pages are taken from memory as they are first written. On Linux the engine
reserves its mappings' pages when it creates them (`posix_fallocate`), so that a full `/dev/shm` fails at the start
rather than with SIGBUS during a measurement; a region has no such call, and whether that matters on a phone is for
the trials.

The input controls come from `engine/src/input_controls_none.cpp`, which lists none, and the system effects from
`sysfx_none.cpp`, as on Linux.

**What changed in the code that Windows and Linux share.**

- In Android's shared libraries, which are compiled with `SCM_PROGRAM_LIBRARY`, each program's `main` is an entry
  function with C linkage instead, `scm_engine_main`, `scm_gateway_main` or `scm_recorder_main`, and the library has no
  `main`; everywhere else, the programs for adb's shell included, `main` stays as it was. A first version renamed
  `main` on every system and called the entry function from a `main` of one line. With that, gcc 13 on Linux inlined
  the small function `reply()` of `engine_main.cpp` into the renamed function and warned twelve times that a reply's
  text did not fit its field; with the function named `main` again, the same tree compiles without them. So the
  rename was kept to Android's libraries, and Windows and Linux compile the programs as before.
- Two features of C++20 are missing from LLVM's libc++, as NDK r30's headers and libc++'s own status pages show
  [AD41]: `std::chrono::clock_cast` and `std::atomic<std::weak_ptr>`. The five places that turned a file's time into
  seconds since 1970 with `clock_cast`, in `calibration.cpp`, `files_data.cpp`, `impedance.cpp` and `record_web.cpp`,
  now call `fs_time_seconds` of the new header `gateway/src/file_time.h`. Under libc++ it converts with
  `file_clock::to_sys`, one of the two conversions that the standard lets a `file_clock` offer [AD42]; elsewhere it
  calls `clock_cast` as before. The handle through which a Stop request reaches the engine (`gw_core.cpp`) was an
  atomic weak pointer; on every system it is now a weak pointer behind a mutex of its own, held only to copy it.
- The modulation's checks (`mod_checks.cpp`) compare the lines of a frequency-modulated tone with Bessel functions from
  `std::cyl_bessel_j`, one of the mathematical special functions that libc++ has not finished [AD41]. Under libc++ the
  check takes them from `jn`, a POSIX function of the C library, which Android's libm provides.
- The crash report on Android walks the stack with the NDK's unwinder on every version, since `backtrace()` comes only
  with API 33 [AD21], and names each frame's module and nearest exported function with `dladdr`, in the form that
  `backtrace_symbols_fd` writes. It then hands the crash on to the handler it replaced. On Android every dynamically
  linked program starts with handlers that write a crash dump to the system's log and a tombstone to
  `/data/tombstones` [AD43]; ending the program with the signal's default action, as the report does on Linux, would
  lose both. A fault that an instruction caused recurs when the report's handler returns, and so reaches Android's
  handler with its own address; a signal that a process sent, such as the one of `abort()`, is sent again. The reports
  on Windows and Linux are as they were.
- `engine_dir.cpp` removes no mapping's name on Android, where a region has none.
- The platform checks (`platform_checks.cpp`) check Android's regions in place of Linux's names: a region is created
  and zero-filled, a second one under the same name is a region of its own, opening by name is refused, and the sweep
  removes nothing. The check of the engine's directory waits for step 3. Two of the gateway's 43 check programs are not
  built for Android, `engine_link_check` and `recorder_check`, since each puts a stand-in engine's mappings under
  Linux's names for a gateway or a recorder to open.

**What was checked.** The Android build from a fresh configuration with `--checks` gave no warning, the six outputs,
20 engine diagnostics and 41 gateway check programs. Each output needs only the four libraries above, each library
exports its entry function, and the programs are position-independent executables for Android's linker,
`/system/bin/linker64`. The Linux build of the same tree, `build.sh --run-checks` in a scratch home folder with the
Linux test computer's static libraries, passed every check twice, 11 engine diagnostics, 43 gateway check programs
and 32 page checks: first with `main` renamed on every system, when gcc gave the twelve warnings above, and again
after the rename was kept to Android's libraries, when the files compiled anew gave none. The Windows build was not
compiled. Its share of the changes is the call of `clock_cast` moved into `file_time.h`, the mutex of the Stop
request's handle, and new branches of the programs and of two checks that Windows does not compile; it is to be
compiled before the branch is merged.

**Replies longer than their field, found on the way.** The warnings of the first version were right about the texts.
The command ring's reply field holds 32 bytes (`engine/src/command_ring.h`), so a reply keeps at most 31 characters,
and at least four of the engine's replies are longer and reach the gateway cut, on every system: "demodulator
settings out of range" (33 characters), "fast demodulator settings out of range" (38), "statistics window set and
started again" (39) and "PLL started; finding the frequency" (34). gcc saw these four because their texts are
written where `reply()` is called; a reply built from a text known only when it runs may be cut as well. The fix is
not part of the port and is the user's choice: shorter texts, which change nothing else, or a wider field, which
changes the command ring's layout and with it every client that reads it.

**What the build leaves to the later steps.**

- The checks on the phone. The gateway's checks read their reference data at the path of the source folder compiled
  into them (`GATEWAY_SOURCE_DIR`), and the engine's check of the input controls likewise (`SCM_DIAG_DATA`); run over
  adb they need the data pushed to the phone and a build that names the phone's folder. Checks that open a mapping by
  its name cannot pass before step 3.
- The stop in the app's processes (step 4). The engine and the recorder stop through signal handlers that act for the
  whole process, which any of its threads may run. The gateway instead blocks SIGINT and SIGTERM in the threads it
  starts and waits for them on a thread of its own; in a service's process the threads that Android started before the
  gateway do not block them, so a SIGTERM delivered to one of them would end the process at once, without the
  gateway's stop. Step 4 needs a handler there or a stop call from the service. Before it sends a recorder SIGTERM,
  the gateway also checks that `/proc/<pid>/comm` names the program `recorder` (`record_files.cpp`); what that file
  holds for a service's process, whose program is Android's own, is to be read on the phone, and the check may have to
  name the recorder's service instead.
- The debug information. The APK step strips the libraries and keeps the unstripped ones in the build folder, from
  which a tombstone's addresses can be read back to functions and lines.
- The C++ library linked into each output. That is sound while each program runs in a process of its own and the JNI
  library of step 4 passes it only C types, the arguments as strings; otherwise the NDK's shared C++ library would
  have to serve them all.

On the Linux test computer the build's folders lie under `~/scm-work/android-port` and its logs in
`~/scm-work/logs/android-build`. `scripts_archive/android_port/sync_tree_linux.sh` sends the worktree there, committed
or not, and copies only the files that changed, so that ninja rebuilds no more than it must.
