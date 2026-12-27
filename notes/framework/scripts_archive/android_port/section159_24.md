### 159.24 The app records: one recorder service waits idle from the engine's start, and a recording takes it through a socket

The user asked for recording from the app and suggested a recorder service that starts with the engine and waits idle
until a recording starts. Since a phone has no use for two recorders at once, the user also asked that the app record
one recording at a time, so that the gateway's own logic could stay as it is. The user chose `org.soundcardlab` as the
application id and agreed that the debug key be made on the Linux test computer. This subsection records how the
gateway hands a recording to the app's recorder, how the recorder's service lives and is renewed, and what the build
showed.

**What the gateway does elsewhere.** On Linux the gateway starts the recorder as a program beside its own executable,
with its standard output and error in a new log beside the recording and its standard input from `/dev/null`
(`start_process` in `record.cpp`); it follows the child with `waitpid` for at most 4 s, until the recorder has
registered in its status folder, and from then on by the status file and the process's number (`process_alive`). It
stops a recorder with SIGTERM, after checking that the process registered and that `/proc/PID/comm` reads "recorder"
(`rec_stop_event_set`). Exports run as threads of the gateway, not as recorders (`export_sidecar`). In the app none of
the start works: the gateway's executable is Android's `/system/bin/app_process64`, beside which no recorder lies, and
a process the gateway started itself would not be one of the app's services (Section 159.10).

**The recorder's service.** `RecorderService` runs in the app's process `:recorder`. The engine's service binds it as
the engine starts, which ranks its process with the engine's, and its thread then listens, idle, on the abstract
socket `soundcardlab-recorder` (`Bridge.waitRecorder` in the JNI bridge). A recording's request takes it: the service
stops listening, answers with its process's number, points its standard output and error at the recording's log that
came with the request, runs the recorder's entry function with the request's arguments (`Bridge.runRecorder`), and
once the recorder has returned tells the gateway the exit code and ends its process, so that the next recording meets
the recorder's statics afresh. The engine's service sees the binding's end, unbinds and binds a fresh service at once.
Android would start the service again by itself while it stays bound, but late: after 1 s, a delay that grows fourfold
each time the service is killed before it has run for 60 s, with at least 10 s between restarts [AD49], so that short
recordings in a row would leave the app without a ready recorder for longer and longer. The service's state lies
beside the programs' (`files/logs/recorder.state`: idle, running or ended), and the activity shows it as ready,
recording or starting.

**The gateway's side.** The gateway's service sets `SCM_APP_RECORDER` to the socket's name, which tells the gateway
that it runs in the app (`app_recorder.h`, `app_recorder.cpp`). `start_process` then builds the same arguments and the
same new log as on Linux and, where it would call `posix_spawn`, hands both to the service instead: the arguments in
one message on a SOCK_SEQPACKET connection, the log's descriptor with SCM_RIGHTS, as the hub passes descriptors
(Section 159.17). The reply is the recorder's process number, which is also the number the recorder registers with,
so `process_alive` and the status files work as on Linux. The connection stays open and carries the recorder's exit
code at its end, which the gateway's 4 s of following read instead of `waitpid` (a handle of a third kind in
`record_files.cpp`). The stop's check accepts, beside "recorder", a process whose name, the first string of
`/proc/PID/cmdline`, ends in ":recorder", since an app's process is named after the application id; the SIGTERM then
reaches the recorder's own handler, which works on whichever thread it lands (Section 159.23). The messages' layout
lies in `app_recorder.h`, which the bridge includes too. From adb's shell, where the variable is not set, the gateway
starts the recorder program as before, which is what `recorder_check` and `rec_trigger_check` exercise.

**One recording at a time.** While the recorder records, or armed waits for its trigger, no service listens, so a
second start finds no listener and is refused with a sentence that says the app records one recording at a time and
that the next recorder is ready a moment after the last has ended; the gateway shows it as it shows any refused start.
The engine's own rule of one armed recorder (Section 7 of `recording.md`) is unchanged.

**At Stop.** After the engine has returned, a recorder that runs sees the engine's heartbeat lapse, which takes 0.5 s
(`engine_link_check`), and closes its files. The engine's service waits for that, for at most 10 s, while it still
binds the recorder and stays in the foreground, so that Android does not end the recorder's process in the middle of
its files; only then does it unbind the recorder, whose idle successor ends at once, and end its own process.

**The application id and the key.** `build_apk.sh` now gives the APK the id `org.soundcardlab` unless `--app-id`
names another. The debug key was made on the Linux test computer as Android's own debug key is (`keytool`, alias
`androiddebugkey`, password `android`, the name "CN=Android Debug,O=Android,C=US", 2048-bit RSA), in the app build's
home folder (`~/.android/debug.keystore` there), outside the repository; the script signs with that file by default
and, where it is missing, gives the command that makes it.

**Built and signed, not yet installed.** On the Linux test computer, in the app's own folders, `build_android.sh`
rebuilt the gateway and the recorder without a warning, and `build_apk.sh` built and signed an APK of 22,657,023
bytes. apksigner verifies it with the APK Signature Scheme v3, which phones from API 28 read, signed by "CN=Android
Debug, O=Android, C=US" with the key above. aapt2 reads back the id `org.soundcardlab`, API 28 as the lowest version
and 36 as the target, and the services in their processes: `:engine` with the types microphone and mediaPlayback,
`:gateway` and `:recorder`. The bridge exports its four calls. On Linux the same tree built afresh, in folders of its
own, without a warning, and passed all its checks: the 11 engine diagnostics, the 43 gateway check programs and the 32
page checks, `recorder_check` and `rec_trigger_check` among them. The changes to `record.cpp` and `record_files.cpp` are
Android's alone apart from the handle's new field, so those two checks still run the recorder program as before.

**Still open.** Installing the APK on the test phone and trying the app together, the recording included, which waits
until the phone is online again; and the battery's exemption from Doze (Section 159.7).
