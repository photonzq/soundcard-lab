### 159.23 Step 4 written: the app starts and stops the programs, takes the network and the port, and shows the pages' address and the console

While the time rule of Section 159.21 is looked into elsewhere, the user asked for the app: Start and Stop, the port
the gateway listens on, set before Start, the address at which a computer opens the pages, and the console. This
subsection records how the app is built on the choices of Sections 159.7, 159.10 and 159.17, where it departs from them
and why, and what is still open.

**What the app is.** One activity, `MainActivity`, and a service per program, each in an Android process of its own:
`EngineService` in the process `:engine`, the foreground service of the types microphone and mediaPlayback, and
`GatewayService` in `:gateway`; the recorder's service is the next part. Each service loads the JNI bridge,
`libscmbridge.so` (`android/jni/scm_bridge.cpp`), which sets the program's `HOME` and `TMPDIR` to the app's own folders,
points its standard output and error into the program's log, gives it `/dev/null` as standard input, opens the program's
library by name (`libengine.so`, `libgateway.so`) and calls its entry function on a thread of the service. The thread's
stack is 8 MiB, the stack the programs' main thread has where they run today (`ulimit -s` gives 8192 KiB on the Linux
test computer); a Java thread's default is much smaller. `HOME` alone places what the programs keep, since the
gateway's folders and the engine's FFT wisdom fall back on it where no `XDG_` variable is set, and an app's process sets
none.

**Start and Stop.**

- Start checks the port, from 1024, the lowest port that Linux lets a program without privileges listen on, to 65535,
  takes the chosen interface's IPv4 address as it is at that moment, asks for the microphone permission the first time,
  and starts the engine's service in the foreground: with the types microphone and mediaPlayback from API 30, where the
  microphone's type first exists, with mediaPlayback alone on API 29, and without a type on API 28. The service starts
  the engine with its defaults and binds the gateway's service with the address and the port. The binding starts the
  gateway with `--host`, `--port` and `--web`, the pages unpacked from the APK's assets once per installed APK, and
  ranks the gateway's process with the engine's (Section 159.10).
- Stop unbinds the gateway, whose service then calls the gateway's stop; the engine's service waits until the gateway's
  state says it has ended, for at most 5 s, and then calls the engine's stop. Once the engine has returned, its service
  leaves the foreground, stops and ends its process; should the engine not return within 10 s (it returned within 0.1 to
  0.6 s in every run on the test phone, Sections 159.12 to 159.16), the service ends the process anyway and says so in
  the console. The gateway's service ends its process once the gateway has returned and nothing binds it. Each run thus
  starts in processes of its own, with the programs' statics afresh, as Section 159.10 asks.
- If the engine returns by itself, as when its streams do not open, its service ends the gateway too. If the gateway
  returns by itself, as when it finds no port to take, the engine runs on and the console says why; the gateway's
  service waits for its unbinding before it ends its process, so that Android does not start the gateway again on its
  own.

**A stop call in each program, not a signal.** Section 159.10 expected the engine and the gateway to stop on SIGTERM in
their processes as they do from a shell. In an app's process, though, the threads that Android started before the
program do not block SIGINT and SIGTERM, and a signal sent to the process reaches one of them. The engine would still
stop, since its handlers set its stop flag on whichever thread they run. The gateway would not: it blocks both signals
in its own threads and takes them with `sigwait` on a thread of its own (`stop_on_signals`), so the signal would meet a
thread of Android's, where its default action ends the process at once, without the gateway's own stop (the goodbye on
mDNS, the server's close). Each program therefore has a stop function beside its entry function, which the bridge
calls: `scm_engine_stop`, the store into the engine's stop flag that its signal handler makes, and `scm_gateway_stop`,
the gateway's quit set under its lock, as its signal thread does. Both exist only in the programs' libraries; from adb's
shell the programs stop on signals as before. The recorder is not concerned: the gateway stops it with SIGTERM, which
the recorder takes with a handler of its own (`rec_stop_event_create` in `record_files.cpp`), and a handler runs on
whichever thread the signal reaches.

**The network, the port and the address.** The list offers each interface that is up with an IPv4 address, a Wi-Fi
interface first where no choice is saved, then every network (0.0.0.0) and this phone alone (127.0.0.1): the
interface is chosen in the app, as Section 159.17 records. Before Start the activity shows the address that the choice
and the port will give; while the gateway runs, it shows the addresses from the gateway's own lines "open
http://ADDRESS:PORT/", since the gateway takes the next free port when the one asked is taken. The network and the port
are locked while the programs run, and both are kept for the next start, as is the box that keeps the screen on, which
sets `keepScreenOn` on the activity's view (Section 159.7).

**The console.** Each program's standard output and error go straight into its log file, `files/logs/engine.log` and
`gateway.log`, which its service starts empty at each run, and the activity reads the new lines of both four times a
second and shows them in one console, the newest 2000 lines, each tagged with its program unless it carries the tag
already. Section 159.10 had each service read a pipe and pass the lines on. A file needs no reader in the service, a
program can never wait on a full pipe whose reader has stopped, and the last run's console stays readable after the
activity or the programs have ended. Each program's state, running with its process's id or ended with its exit status,
lies in a file beside its log; a state that says running while its process is gone shows as such.

**The build.** `android/build_apk.sh` builds the APK on the Linux test computer without Gradle: the Java classes at
Java 8's level against `android.jar` of API 36, d8 for API 28, aapt2 for the manifest and for the pages as assets, the
bridge with the NDK's clang, with libc++ linked in and pages of 16 KiB, the three programs' libraries that
`build_android.sh` builds, zipalign, and apksigner with the keystore given. The manifest needs no resources: the
label is literal, and the theme and the notification's icon are Android's own. The application id is still the user's
choice (Section 159.9 left the package name open): the script takes it with `--app-id` and has no default, the Java
classes keep a namespace of their own, `scm.app`, and aapt2 gives the APK the id chosen. Signing needs a keystore,
which does not exist yet: making one as Android's own debug keystore is made waits for the user's word.

**Built, not yet installed.** On the Linux test computer, from the branch's HEAD with the app's changes only, in
folders of their own so that another session's builds stay apart (`send_app_tree_linux.py`), `build_android.sh` built
the three programs afresh without a warning, each library exporting its entry function and its stop function, and
`build_apk.sh` built an APK of 22,585,614 bytes: the manifest, `classes.dex` (30,968 bytes) and, under
`lib/arm64-v8a`, the bridge (382,792 bytes, needing only `libdl`, `libm` and `libc`, its segments aligned to 16 KiB)
and the three programs' libraries. aapt2 reads back from it the application id given, API 28 as the lowest version
and 36 as the target, the five permissions, the launcher activity, the label and the native code arm64-v8a. The Java
compiler's one note concerns the call that reads the system bars' room below API 30, which is deprecated and used there
on purpose. That build's id was a placeholder, `org.example.soundcardlab`, and the APK is not signed, so no phone
installs it.

**Still open.** The application id and the debug key, which are the user's; installing the APK on the test phone and
trying it together; the recorder's service, through which the gateway starts the recorder in the app (Section 159.10).
Until it exists, a recording asked from the pages that the app serves fails with "The recorder did not start", since
the gateway looks for the recorder beside its own executable (`record.cpp`), which in an app's process is Android's
`/system/bin/app_process64`. Also open are the battery's exemption from Doze (Section 159.7) and the shared input's time
rule (Section 159.21).
