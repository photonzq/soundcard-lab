### 159.27 The app on the test phone: the recorder died on adjtimex, which Android forbids to apps; Stop, which did nothing at first, worked in the next build; and the app is named Soundcard Lab Engine

The user installed the app of Sections 159.23 and 159.24 on the test phone and tried it with recordings. The app ran,
but the Stop button did nothing, and each recording ended about a second after its start. The user also asked that the
app be named Soundcard Lab Engine, since to the user the whole backstage is the engine, and set a rule for every probe
of the phone. This subsection records the causes as far as they are known, the fixes, and the second trial, in which
Start, a recording and Stop worked.

**The recorder died on adjtimex, which Android forbids to apps.** In the first trial each of three recordings left a
log, a `.blocks` file and an `.f32` file of 0 bytes and no sidecar, and the engine's log shows each recorder connecting
and its slot freed within a second. `rec_start` (`recorder_core.cpp`) creates the two data files and then calls
`clock_sync`, which asks `adjtimex` whether the system keeps its clock synchronized, for the sidecar's `synchronized`.
Android's seccomp filter for apps forbids that call: bionic's list of the calls taken from apps holds
`adjtimex(struct timex*) all` (`SECCOMP_BLOCKLIST_APP.TXT`, line 33), and the policy "is applied only to zygote spawned
processes" [AD50], which are the apps' processes and not those of adb's shell. That is why the recorder passed
`recorder_check` from adb's shell on the phone (Section 159.19) and died in the app. The filter answers a forbidden call
with `SECCOMP_RET_TRAP` (`Disallow` in `seccomp_policy.cpp` [AD50]), the kernel "sending a SIGSYS signal to the
triggering task without executing the system call" [AD51], and the default action of SIGSYS is "to terminate the
process and dump core" [AD52]. The recorder thus ended before it wrote a line, with its two data files just created.

**On Android the recorder leaves the clock's synchronization unknown.** `clock_sync` no longer calls `adjtimex` on
Android and leaves the synchronization unknown, as on Windows, so that the sidecar's `synchronized` is null there, and
`recorder_check` expects null on Android as on Windows. On Linux and Windows both files compile as before.

**No other call in the app's libraries is forbidden.** An app links libc dynamically, so every libc function that the
app's libraries call is one of their undefined dynamic symbols. `seccomp_scan.py` lists those symbols for the four
libraries in the APK (`libengine.so`, `libgateway.so`, `librecorder.so` and the bridge, `libscmbridge.so`) with the
NDK's `llvm-nm`, and compares them with the 34 entries of bionic's two lists of calls taken from apps,
`SECCOMP_BLOCKLIST_APP.TXT` and `SECCOMP_BLOCKLIST_COMMON.TXT` [AD50]. With the fix, `adjtimex` is gone from the
recorder's library. Four names remain, and none of them makes a forbidden call.

- `syslog`, in all four libraries. The list's `syslog(int, char*, int)` (line 39) is the system call that reads the
  kernel's log, which bionic offers as `klogctl` (`klogctl:syslog` in `SYSCALLS.TXT`, line 322), while the libraries
  call libc's `syslog`, whose line bionic's `vsyslog` hands to Android's log with `async_safe_format_log` (`syslog.cpp`)
  [AD50]. The call comes from the C++ runtime that each library links in: the NDK's `libc++_static.a` and `libc++abi.a`
  reference `syslog` from `verbose_abort.cpp` and `abort_message.cpp`, which on bionic write an abort's message to
  Android's log through `openlog` and `syslog` [AD53].
- `setgid`, `setgroups` and `setuid`, in the gateway's library, which the list forbids on 64-bit phones (lines 15, 30
  and 17). They lie in civetweb's `set_uid_option` (`civetweb.c`), which calls them only when the option `run_as_user`
  names a user other than the current one; the option has no default value (`civetweb.c`, line 2068), and the gateway
  never sets it.

The raw `syscall`, which all four libraries import, makes calls that no name shows. Disassembled, the libraries call it
in two functions only. The engine's, the gateway's and the recorder's libraries call it twice in libc++abi's
`__cxa_guard_acquire` with 178, gettid (`PlatformThreadID` in `cxa_guard_impl.h`), and every library calls it once in
libunwind's `UnwindCursor::setInfoBasedOnIPRegister` as `syscall(135, -1, address, NULL, 8)`: `rt_sigprocmask` with a
"how" that is invalid on purpose, libunwind's test whether an address can be read (`isReadableAddr`, where EFAULT means
it cannot) [AD53]. The numbers are arm64's, from the kernel's table of system calls [AD51]. Bionic allows both, `gettid`
in `SECCOMP_ALLOWLIST_COMMON.TXT` (line 12) and `rt_sigprocmask` in `SYSCALLS.TXT` (line 258), and neither list of calls
taken from apps names them [AD50].

**The app is named Soundcard Lab Engine.** The app's label and its notification's title are now "Soundcard Lab Engine"
(`AndroidManifest.xml`, `EngineService.java`), and the notification says "Running".

**Stop did nothing in the first build, and the trial's files do not say why.** After the Stop presses of the first
trial both state files still said running, the engine's log had gone on, and neither program's log had a line from a
stop. In the build of Section 159.23 the engine's service answers Stop in `stopAll`, whose main path leaves traces: it
unbinds the gateway, whose service then calls the gateway's stop, and if the engine has not returned 10 s after its own
stop, it writes a line and ends the engine's process. Two paths leave none. A Stop that finds `stopping` set returns at
once, but only an earlier Stop or the engine's end sets it. A Stop that reaches an object of the engine's service other
than the one that started the engine finds no run, since the run was kept in fields of that object, and that object
calls `stopSelf` and returns. Outside the service, the Stop would not have reached it at all if the activity had
disabled the button, which it does when it finds neither program's process under `/proc`. Which of these happened, the
first trial's files do not say.

**What the second build changed.** The run is now kept per process, in static fields of `ProgramService`, so that every
object of a service in that process finds it; the program's end goes to the object that Android keeps at that moment,
or, with none left, ends the process. The app also writes down what Start and Stop do. The activity appends each press
of Start and Stop, with the time, to `files/logs/app.log`, and says once when a state says running in a process that it
cannot find. The engine's service names its object at Start and at Stop, says whether the engine runs, and writes each
step of the stop into the engine's log; the gateway's service says whether it found the gateway's stop. `build_apk.sh`
gained `--debuggable`, which passes aapt2 `--debug-mode`, which "Inserts android:debuggable="true" in to the application
node of the manifest" [AD54], since `run-as`, through which adb reads an app's own files, refuses an app that is not
debuggable ("Reject any non-debuggable package" [AD55]). The option is for trial builds; without it the APK is built as
before.

**The probes of the phone ask about the app alone.** At the user's rule, no probe of the test phone may learn anything
about another app, not even which apps are installed or running, and the filtering happens on the phone, before
anything leaves adb. The probes read the app's own files through `run-as org.soundcardlab`, and look for the app's
processes with `pidof` by their exact names (`org.soundcardlab`, and the same with `:engine`, `:gateway` and
`:recorder`), run under `run-as` as well. Lists of packages or processes, the system's dumps and the system's log are
not read; the app's own lines in Android's log would be read only with the user's leave, filtered on the phone to the
app's processes.

**The second trial: Start, a recording and Stop worked.** The user started the engine, recorded from the pages, stopped
with the app's Stop, started again, and ended that run with the pages' Shutdown, and reports that all of it worked. The
app's files show the rest.

- The activity's log shows Start, Stop about eight minutes later, and a Start four seconds after the Stop that began a
  new run in a new process. The old run's service would have answered that Start with "Start again while the engine
  runs" and started nothing, and the activity offers Start only when it finds neither program running, so the old run
  had ended within the four seconds.
- The second run ended from the page: the gateway had the engine shut down and then stopped itself, both states read
  `ended 0`, and the gateway's log shows the engine's service letting the gateway go. Afterwards none of the app's four
  processes was left.
- The Stop's own lines are lost, since each Start empties the programs' logs (`startProgram`) and the next Start came
  four seconds after the Stop. Which object took that Stop is therefore not known.
- The trial rules out a Stop button disabled because the activity cannot see the programs' processes: the activity
  found the processes of both runs and named them, and reported as not found only the two processes of the first
  trial's run, which the installation of the new APK had ended.
- The recording's files were no longer in the app's folder when the files were read, since the user had deleted them
  on the Files page, so its sidecar, with `synchronized` null, is still to be seen.

**Two of the new lines are to be read with care.**

- "Android has destroyed the gateway's service object … while the gateway runs" comes at every end of the gateway, not
  only in trouble. The engine's service unbinds the gateway's service, which calls the gateway's stop, and Android then
  destroys the object at once, since "the system destroys the service" when "the last client unbinds", unless the
  service was started [AD56], while the gateway is still returning. The line tells something only for the engine's
  service, which is started, not bound.
- An object's name in these lines is its `identityHashCode`, which tells objects apart within one process only: in the
  second run the engine's service object and the gateway's had the same name, 7bcc330, in their two processes.

**Built from HEAD with the app's own changes, and the trial's build.** The first build after these fixes had taken in
another session's uncommitted files of the shared worktree. The new `send_own_paths_linux.py` sends HEAD with the
working copies of named paths only to a folder of the app's own on the Linux test computer; from that tree the APK
built without a warning. At the user's word, the trial's APK was then built from the whole worktree
(`sync_tree_linux.sh`), with the changes of Section 159.26, which were committed unchanged afterwards. It built without
a warning, is 22,657,023 bytes and debuggable, and was installed over the first trial's APK, which kept the app's data.
Its sources equal the committed tree but for the comments that name this subsection. The changes to the recorder and to
`recorder_check` are Android's alone, so on Linux and Windows both compile as before, and the Linux checks of Section
159.24 stand.

**For the user's decision.** Three small changes would make the next Stop's lines certain to be read: keeping each
program's log of the run before as `<program>.previous.log` when a run starts, so that a Start no longer erases the
lines of the last Stop; writing the destroyed-object line only when no stop was asked in that process, so that it no
longer comes at every end of the gateway; and writing the process's number beside each object's name.

**Still open.** A trial with Start and Stop whose logs are read before the next Start; `recorder_check` from adb's shell
on the phone, which now expects `synchronized` null on Android; and the battery's exemption from Doze (Section 159.7).
