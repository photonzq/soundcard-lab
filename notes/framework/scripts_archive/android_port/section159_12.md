### 159.12 The engine's first runs on a phone: it starts without streams, holds its memory and stops on either signal

With a phone at hand, the user asked for the current engine build to be tried in a minimal configuration, to see
whether anything is obviously wrong. The test phone has Android 16 (API 36) on arm64-v8a and is reached over adb by
Wi-Fi from the Linux test computer; the programs run as adb's shell user (uid 2000) from `/data/local/tmp/scm`. Nothing
is obviously wrong: the engine starts, runs and stops as it does on Linux, within the limits of the stand-ins of
Section 159.11. One thing stands out: the 244 system libraries that `libandroid` brings into the program, loaded at
every start of the programs run from adb's shell, which the app's processes should have loaded already.

**What ran.** `engine_smoke_run.sh` pushes the engine and `engine_smoke_phone.sh` to the phone and runs the script
there. The engine's smallest configuration is its defaults with the stand-in backend: the engine refuses `--no-capture`
together with `--no-render`, and with its defaults the stand-in refuses both streams, so the engine runs without
either. The script runs it so three times, stopped by SIGINT after 4 s, by SIGTERM after 4 s and by SIGINT after 20 s.
While each run lasts, it reads the process's state, threads and memory from `/proc` and lists the shared regions mapped;
it then sends the signal, measures the time to the end in steps of 0.1 s, and prints the exit status and the engine's
output. Before that, `engine --help` printed the usage and ended with status 2, as on Linux.

**What the runs showed.**

- The engine printed the stand-in's sentence for both streams, with its own advice to choose a device in a page's
  Settings, and went on: it published its directory `/scm-2000-engine`, its control and command mappings, and the
  device list and the input controls, five regions in all, which Android 16 gives as ashmem regions
  (`/dev/ashmem//scm-2000-…` in the process's memory map), and reported itself running with one thread.
- It stopped about 0.1 s after SIGINT and after SIGTERM, the first step at which the script looks, each time with the
  line "stopped" and the exit status 0.
- Its memory held still: 6,660 to 6,664 kB anonymous and 676 kB in its shared regions after 4 s and after 20 s, and the
  peak equal to the resident size.
- The phone's log held nothing of the engine's. These first runs read the whole log of their 25 seconds, 427 lines
  from every app and service, and kept on the Linux test computer the lines that named the engine's folder, an SELinux
  denial, a fatal message of the C library or Android's crash handler; only adb's own records of the commands matched,
  and two denials of system services of the phone's own. That read more than the check needs. adb's shell may read
  every process's lines, since Android's log service lets a reader in the group `log` read them all and the shell
  belongs to it, while an app outside that group reads only its own [AD44]; the limit therefore has to lie in what is
  asked. At the user's word the script now asks logcat, on the phone, for the engine's process alone: its lines since
  its start (`--pid` with `-T`), where an SELinux denial of it or a fatal message of its C library would appear, and
  the one line of the crash buffer in which Android's crash handler names it (`-e`). No other process's line leaves the
  phone. In this form the script has not run yet; its next run is to show both reads empty, as they should be on a run
  without trouble.

**The system libraries that `libandroid` brings.** Of the engine's 40 MB resident, 32.6 MB are mapped files: 244 shared
libraries, every one from the system's partitions, against 456 kB from the engine's own file. They come from
`libandroid.so`, which the engine links only for `ASharedMemory` (Section 159.11). On this phone that library itself
needs 32 others, among them `libandroid_runtime.so` with 96 of its own, `libhwui.so`, `libgui.so`, EGL and GLES, as
`readelf` there lists them. The pages of mapped files are shared with every process that maps the same files, so they
cost the phone little memory. In the app of step 4 the services' processes belong to Android's framework, which loads
these libraries itself, so linking `libandroid` should add nothing there; that is to be confirmed with the app's
processes. For the programs run from adb's shell it means some 240 libraries loaded at every start. Should that start
matter, the regions could come from `memfd_create` called through `syscall()`, since bionic has the function itself
only from API 30 [AD21], with the descriptor passed on as `ASharedMemory`'s would be; whether the system's filter of
system calls allows it from API 28 would have to be checked first. Nothing was changed: the choice is the user's, and
`ASharedMemory` is the documented way.

**What these runs did not cover.** No stream ran, since the backend is still the stand-in; no gateway attached, since
another process cannot yet open the engine's regions; and none of the check programs ran on the phone, since their
reference data still has to be pushed there (Section 159.11). The runs' outputs are in
`~/scm-work/logs/android-build/phone-smoke2.log` and `phone-rss-files.log` on the Linux test computer, and
`engine_rss_files_phone.sh` gives the breakdown of the mapped files.
