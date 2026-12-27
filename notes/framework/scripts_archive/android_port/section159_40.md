### 159.40 The user's choices of Section 159.32, as built, and the forbidden names: the input's name left as it is, the low-latency mode as a Settings checkbox on by default, and CivetWeb's run_as_user left out of the Android build

**The user's choices.** Of the choices of Section 159.32 the user left the empty input name as it is ("leave it, too
minor", choice 1c) and chose a checkbox in the Settings dialog, on by default, for the shared streams' latency
(choice 2c, "checkbox and default on"). The user's words named the input, while the observation of Section 159.31 was
the output's, so the checkbox serves both directions.

**The low-latency checkbox, as built.** In the engine, `StreamConfig` gains `low_latency`, and `aaudio_stream.cpp`
opens a shared timer-driven stream in `AAUDIO_PERFORMANCE_MODE_LOW_LATENCY` when it is set, as it opens an exclusive
or event-driven one. `engine_main.cpp` keeps the flag for both directions, on from the start, and passes it to every
stream it opens. A new command, code 101 (`CMD_STREAM_LATENCY`, `iargs[0]` 1 or 0), sets it. The streams' status
shows it in a word that was reserved (`reserved_v5`, now `low_latency_asked`), at once for the streams in use, and a
shared stream takes it when it next opens. In the gateway, the page message `{type: "latency", low_latency}` becomes
code 101, and the stream objects carry `low_latency`. On the page, the checkbox "Low latency in shared mode" stands
under the audio interface's lists on Android only, with its explanation behind an information icon; it is ticked as the
streams' status says, and ticked before any stream opens. A change sends the message and then reopens the shared input
and the shared output that are open, through the dialog's own reopening, which asks first where a reopening stops the
tone or restarts what the page keeps. Every AAudio stream's console line already names the performance mode granted
beside the one asked. The other systems keep the flag and ignore it, and the checkbox stays hidden there.

**What the default changes.** With the box ticked by default, Android's shared streams now open in the low-latency mode,
where before they opened in the ordinary mode. On the test phone the ordinary mode's bursts of 4800 frames (100 ms)
left 106 ms after AAudio's buffer (Section 159.31). The low-latency mode's bursts and latency on the phone have not
been measured, nor whether the engine's timer loop keeps up with them (Section 159.32).

**The forbidden names.** The user asked why the libraries still carry names from Android's lists of calls forbidden to
apps (Section 159.36's check) and asked for that to be fixed.

- `setgid`, `setgroups` and `setuid` in `libgateway.so` came from CivetWeb's `run_as_user` (`set_uid_option`, called
  in `mg_start`), which the gateway never sets. A second local change of `civetweb.c` leaves it out of the Android build
  (`gateway/README.md`, "CivetWeb"; commit 78116e04), and `libgateway.so` and the gateway program no longer import
  them; the Android build gave no warning.
- `syslog` is a false match. The list's entry `syslog(int, char*, int)` names the kernel's syslog system call, whose
  bionic wrapper is `klogctl` (bionic's `libc/SYSCALLS.TXT`, line 322: `klogctl:syslog(int, char*, int)`), whereas
  `syslog()` in `libc/bionic/syslog.cpp` (line 48) writes to Android's log through `async_safe_format_log` (line 86).
  The NDK's libc++abi calls it from `abort_message` to put a fatal C++ error into the log [AD53], so it stays; a check
  should match `klogctl` there, not `syslog`.
- `syscall` is on neither list. It is the raw entry point, which the NDK's runtime uses for `gettid` and
  `rt_sigprocmask` (Section 159.27), both allowed.

The app's session, whose scan of Section 159.27 it is, has since made `seccomp_scan.py` match the lists' entries
through the functions that bionic's `SYSCALLS.TXT` gives them (c2a02033). On an APK built from HEAD with
CivetWeb's change it finds no forbidden call in any of the app's four libraries.

**The checks.** The Android build (`build_android.sh --checks` on the Linux test computer, from HEAD with this
change's files) and the Linux build with every check run (`build.sh --run-checks`: the engine's diagnostics, the
gateway's check programs and the page checks) both passed without a compiler warning. `page_logic_check` gains six
checks of the checkbox: shown on Android; ticked and unticked as the streams' status says; a tick sending the
message `latency` first and then reopening the shared input and output; hidden on Windows. interfaces.md gains
code 101 in its table of commands, the message `latency` and the status word in Section 17.6. Nothing of it has
run on the phone, where the low-latency mode's bursts and latency, and the timer loop at those bursts, are still
to be seen.
