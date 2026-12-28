### 159.55 A review of the Android port, claim by claim: seven faults fixed, one choice for the user, and the claims that do not hold

The user passed on an outside review of the Android port and asked that each issue it raises be weighed critically,
recorded here with a verdict, and fixed where it is a genuine bug. The review raised sixteen points, grouped as
important, medium and minor. Each is listed below as the review put it, then what the code and the documentation show,
the verdict, and what was done. The code was read at b83705ab; nothing was run on the phone for this triage.

**Claim 1a: the recorder's arguments pass through JNI's modified UTF-8.** The review says that `Bridge_waitRecorder`
in `android/jni/scm_bridge.cpp` makes each of the recorder's arguments a Java string with `NewStringUTF`, which takes
modified UTF-8, so that a character outside the Basic Multilingual Plane (an emoji, say), written in standard UTF-8 as
four bytes, aborts the recorder's process. Android's JNI guide says that "Data passed to NewStringUTF must be in
Modified UTF-8 format", that "you cannot pass arbitrary UTF-8 data to JNI and expect it to work correctly", and that
CheckJNI "scans strings and aborts the VM if it receives invalid input"; CheckJNI is on for an app marked debuggable,
as every trial build is [AD63]. Whether ART's CheckJNI counts a four-byte sequence as invalid could not be read from
ART's source here. The way back is wrong in any case: `runRecorder` turns the Java strings into C strings with
`GetStringUTFChars`, which writes modified UTF-8, so such a character would reach the recorder as two three-byte
surrogates, a different path. The recording's name cannot carry such a character, since the gateway takes letters,
digits, dots, hyphens and underscores only (`rec_valid_name`, `gateway/src/record_files.cpp`), but the folder is the
text the user typed (`--dir`). Verdict: a genuine bug, limited to a folder whose name holds a character beyond the
Basic Multilingual Plane. Outcome: fixed; the arguments stay in the bridge as the bytes the gateway sent, and
`runRecorder` takes them from there, so that no recorder argument passes through a Java string.

**Claim 1b: the recorder's socket waits without a time limit.** The review says that `Bridge_waitRecorder` reads the
request from an accepted connection with no receive timeout, does not check the control message's length or the
truncation flags, and leaks descriptors when several `SCM_RIGHTS` messages arrive. The first point holds: the
connection is read at once, not after `poll`, so a peer that connects and sends nothing keeps the recorder from taking
any recording until the next Stop. The gateway sends its request in one message right after connecting, so only another
process could do this. The other two do not hold: the control buffer has room for one descriptor
(`CMSG_SPACE(sizeof(int))`), so a single control message is the most that can arrive, and where more descriptors are
sent "the ancillary data is truncated (or discarded) and the excess file descriptors are automatically closed in the
receiving process" [AD64]. Verdict: the missing timeout is a genuine weakness; the rest is not.
Outcome: fixed; the accepted connection reads with a 3 s timeout, as the engine's hub gives its clients
(`kRequestTimeoutMs`, `engine/src/shm_android.cpp`), and a connection that sends nothing in that time is closed.

**Claim 1c: the engine's hub can be blocked by one client.** The review says that the hub's accepted sockets have no
send or receive timeout, so that a hung client blocks the hub's one thread in `serve_request`. The hub reads a
connection only when `poll` reports it readable, and its sockets are `SOCK_SEQPACKET`, which delivers a whole message
or none, so a read never waits. A reply could wait only when the client's receive buffer is full, which takes a client
that sends many requests and reads none of the replies. Verdict: not a bug for the engine's own clients; a deliberate
misbehaviour by another process remains possible, which belongs with claim 1d. Outcome: no change.

**Claim 1d: the abstract sockets check no peer and have fixed names.** The review says that any process that may
connect can use the engine's hub (`soundcardlab-engine`) and the recorder's socket (`soundcardlab-recorder`), the latter
running the recorder with whatever arguments and log descriptor it is sent, and that a process holding either name
first takes it over; the fixed names also collide where two copies of the app run. Section 159.17 recorded the fixed
name as the user's choice, the same from adb's shell and in the app, and left the peer unchecked, noting that what keeps
other apps away is Android's separation of apps, which was not examined. Two facts are new. Android runs an app
installed in a work profile, or under another application id (`--app-id`), as a second user id in the same network
namespace, so the second copy's engine cannot take the name. And the gateway sends its recording's log descriptor to
whatever process holds the recorder's name. Verdict: a known limit of a design the user chose, with a collision that
Section 159.17 did not foresee. Outcome: a choice for the user, set out at the end of this subsection.

**Claim 2: a Stop during the gateway's start leaves the gateway running.** The review says that when the gateway's
service is unbound before the gateway's library is loaded, `stopProgram` finds no stop function (`Bridge.stop` opens the
library with `RTLD_NOLOAD`), is never tried again, and the gateway then starts and runs on alone, holding its port,
while the engine's service gives up after 5 s and ends the engine. The code bears this out, and the window is wider than
the review says: `scm_gateway_stop` sets `G->quit`, which `gw_init` sets back to false when the gateway starts
(`gateway/src/gw_core.cpp`), so a stop that comes after the library is loaded but before `gw_init` is lost as well. The
worker thread also starts the program without looking at `stopAsked`. The engine is not affected the same way, since its
flag `g_stop` is never cleared. The review's second point holds too: with the gateway alone, Stop stays enabled, and the
Stop it sends starts a new engine's process whose service finds no engine and stops at once, leaving the gateway. Both
need a Stop right after Start, or an engine that fails within a fraction of a second. Verdict: a genuine bug. Outcome:
fixed; see the fixes below.

**Claim 3: one stray time stamp makes the output skip for good.** The review says that `play_position` in
`engine/src/aaudio_stream.cpp` counts every shortfall above its threshold, the larger of two bursts and the engine's
1 ms tolerance, as frames the device played without data, adds them to the play position for good, and ignores a
shortfall that comes back negative; with the low-latency shared mode, on by default, two bursts may be under the 5 to
7 ms by which Section 159.21 found AAudio's stamps to stray. The mechanism is as described: a single stamp late by more
than the threshold, followed by a correct one, writes an underrun event and moves the output's time line by that many
frames, which the next, negative, shortfall does not undo. The evidence for its happening is not there: the strays of
Section 159.21 were measured on the shared input's legacy path, whose output then ran in bursts of 4800 frames, a
threshold of 200 ms; the stamps of a low-latency shared output, and its burst, were not measured. Verdict: a genuine
weakness of the rule, whose effect on the phone is not known. Outcome: taken up by the session that keeps the engine's
Android side, which the user asked to triage a second review of the AAudio backend (`android_aaudio_review.md`, its
finding 2) and which counts a shortfall there only once it is confirmed; no change here.

**Claim 4: the first fill fails on a short write.** The review says that the render loop's first fill, written without
blocking before the stream starts, fails the stream where AAudio takes fewer frames than asked. The fill is limited to
the buffer size that `AAudioStream_setBufferSizeInFrames` returned, which is what AAudio takes before the start, and the
failure, where it came, would be the stream's error on the console, not a wrong result. No such failure was seen on the
test phone. Verdict: not shown to be a bug. Outcome: no change here; the same triage of the second review (its finding
5) keeps the first fill within the buffer size AAudio reports.

**Claim 5a: the foreground service's notification stays hidden on Android 13 and later.** The review says that the app
neither declares nor asks for `POST_NOTIFICATIONS`. Android's documentation says that on Android 13 or higher "your
app's notifications are off by default" for a newly installed app, and that a user who has not granted the permission
sees the foreground service "in the Task Manager but [doesn't] see them in the notification drawer" [AD65]. The
engine's notification, whose tap returns to the app, is therefore not shown. Verdict: a genuine bug. Outcome: fixed;
the manifest declares the permission, and on Android 13 and later Start asks for it together with the microphone; Start
does not depend on the answer.

**Claim 5b: neither a wake lock nor a Wi-Fi lock is held.** The review says that with the screen off the CPU may sleep
and Wi-Fi's power saving may delay the pages' messages by 100 to 300 ms. The service runs in the foreground with open
audio streams, so its process is not stopped. Android's reference deprecates `WIFI_MODE_FULL_HIGH_PERF` from API level
34, which "is automatically replaced with WIFI_MODE_FULL_LOW_LATENCY with all the restrictions documented on that
lock"; those restrictions, which concern the screen and the app's place in the foreground, were not read in full here,
so whether a lock would help with the screen off is not settled. The delays were not measured. Verdict: not a bug; a
possible improvement, whose benefit is not shown. Outcome: no change.

**Claim 6: a state file can read empty while it is rewritten.** The review says that `AppFiles.write` truncates a
state file before it writes it, so that a reader in between sees an empty file, takes the program as not running, and
may end a recording's service too early. A state file is written only when its program starts and ends, so the window
is short, but it is real: `waitForGateway` and `waitForRecording` read it every 100 ms during a Stop (`LOOK_MS`), and
the main screen every 250 ms (`POLL_MS`). Verdict: a genuine bug, rarely met. Outcome: fixed; a state file is
written to a file beside it and renamed over it, which replaces it in one step.

**Claim 7: NsdManager's callbacks share a field without synchronisation, and a failed registration is withdrawn.** The
review says that the registration's callbacks run on NsdManager's thread and write `announcedName`, which the main
thread writes too, and that after `onRegistrationFailed` the listener stays recorded, so that the next withdrawal
unregisters a listener that NsdManager has already dropped and logs an error. Both hold. The first touches only the name
in two console lines. The second makes every Stop after a failed announcement write "the registration could not be
withdrawn" to the console. Verdict: two genuine faults, of the console's text only. Outcome: fixed; the field is
`volatile`, and a failed registration clears the listener on the main thread. One observation stays open beside this
claim: in the trial of Section 159.51 the gateway wrote that it was announcing, and the app later wrote the withdrawal,
but neither the line of a registration made nor that of one refused came. Neither fault of this claim explains it, since
each callback passes its outcome to the gateway at once (`scm_gateway_announce_outcome`), which writes it while the
request stands (`announce_android_outcome`, `gateway/src/announce_android.cpp`); whether NsdManager called either
callback was not examined.

**Claim 8a: `--keystore` cannot sign with a real release key.** The review says that `build_apk.sh` passes the debug
key's alias and passwords to `apksigner` whatever keystore is given. The script documents `--keystore` as a keystore
made as Android's debug keystore is, and Section 159.53 records that a release is signed with the trial builds' key
until the user chooses otherwise; how the passwords of a key of the user's own are to be given is the open choice K of
Section 159.52. Verdict: not a bug; the documented scope of the option. Outcome: no change.

**Claim 8b: the 16 KiB alignment rests on the NDK's default.** The review says that the presets do not set
`ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES`, so that an NDK before r28 would give libraries aligned to 4 KiB, which fail on
phones with 16 KiB pages. Android's documentation says that "NDK version r28 and higher compile 16 KB-aligned by
default", and that r27 and lower need the linker flags `-z max-page-size=16384` and `-z common-page-size=16384`; the
CMake option the review names leaves `PAGE_SIZE` undefined and does not set the alignment [AD66]. The build uses NDK
30 (`BUILDING.md`). Verdict: not a bug with the NDK the build names; the review's remedy would not give the alignment.
Outcome: no change.

**Minor claim: `rates()` reads one profile's list where another takes any rate.** The review says that where a device
has one PCM profile with a list of rates and another with none, which means any rate, `rates()` in
`SystemReports.java` gives the list. Android's `AudioProfile.getSampleRates()` gives an empty array where any rate is
taken, as `AudioDeviceInfo.getSampleRates()` does (Section 159.54). Verdict: a genuine bug, of no device seen so far.
Outcome: fixed; a PCM profile without a list makes the device's field empty, "any rate".

**Minor claim: raw capture is reported for every input.** The review says that the engine reports raw capture as
supported and active for every input opened with AAudio's preset `UNPROCESSED`, though a device that does not support
it records as with the default source. Android documents the preset as "tuned for unprocessed (raw) sound if
available, behaves like DEFAULT otherwise", and gives `AudioManager.PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED` to tell
which [AD67]. `aaudio_stream.h` defines the two fields on Android as the preset's existence and the request for it, so
the report is as defined but says less than a user reads into it. Verdict: a limit of what is reported, not a fault.
Outcome: no change here; the same triage of the second review takes up the report of processing (its finding 6).
Reading the property in the app and passing it to the engine, as the volume is (Section 159.31), would make the report
say whether the device supports it.

**Minor claim: blocking reads and writes instead of AAudio's callback.** The review says that the engine's own threads
cannot obtain the real-time scheduling that Android gives AAudio's callback thread, which makes low-latency streams more
sensitive to load. That is the design of Sections 159.13 and 159.15, with `nice -19` where real-time scheduling is
refused. Verdict: a recorded design choice, not a bug. Outcome: no change.

**The fixes.**

All seven are in the app's code (`android/`); none of them touches the engine or the gateway.

- The recorder's arguments (claim 1a). `Bridge.waitRecorder` keeps the arguments in the bridge, as the bytes of the
  gateway's request, and returns whether a request was taken; `Bridge.runRecorder` no longer takes them from Java and
  runs the recorder with the kept ones. No argument of the recorder passes through a Java string in either direction.
- The recorder's socket (claim 1b). Each accepted connection reads with a timeout of 3 s (`SO_RCVTIMEO`); a
  connection that sends nothing in that time fails the read and is closed, and the socket waits for the next one.
- The stop during a start (claim 2). The program's thread starts no program once a stop has been asked.
  `stopProgram` calls the stop function again every 100 ms until the program has returned, for at most 30 s, so that
  a stop asked before the library is loaded, or before the gateway clears its flag, still reaches the program; a stop
  function called again does nothing more than the first call did. The gateway's service says on the console that the
  stop will be called again where the first call found no function. And a Stop that finds no engine in its process,
  while the gateway's state shows it running in a process that is there, ends that process, with a line on the
  console; Android lets an app end only processes of its own user id.
- The notification (claim 5a). The manifest declares `POST_NOTIFICATIONS`; on Android 13 and later the first Start
  asks for it together with the microphone, once only, so that a user who refuses is not asked at every Start, and
  Android's settings for the app can allow it later. Start goes on whenever the microphone is allowed, whatever the
  answer about the notifications.
- The state files (claim 6). `AppFiles.writeState` writes a state to a file beside it, `<program>.state.next`, and
  renames it over the state file; the programs' services write their states with it. A rename within one folder
  replaces its target in one step; where it fails, the state is written in place, as before.
- The announcement's callbacks (claim 7). `announcedName` is `volatile`, and a failed registration forgets its
  listener on the main thread, which alone uses that field, so that the next withdrawal does not unregister it.
- The rates (minor claim). A PCM profile without a list of rates makes the device's field empty, "any rate", whatever
  the device's other profiles list.

Built on the Linux test computer from b83705ab with the seven fixes, `build_android.sh --checks` and
`build_apk.sh --debuggable` gave no compiler warning, and javac neither a warning nor a note; the scan of Section
159.39 finds no forbidden call in the four libraries, the bridge's new `setsockopt` included. The fixes are the commits
a1cb0f28 (claims 1a and 1b), 6d2a91c2 (claim 2), 6a60965f (claim 6), e250a71a (claim 7), 09b4cab9 (the rates) and
651624fd (claim 5a). Nothing was tried on the phone. The trials that would show them are a Stop pressed at once after
Start, which should leave no gateway running; a recording into a folder whose name holds an emoji, whose files should
carry the name as typed; and the first Start on Android 13 or later, which should ask for the notifications and then
show the engine's notification in the drawer.

**The choice for the user.**

**The sockets' peers and names (claim 1d).**

1. As chosen in Section 159.17: one fixed name for each socket, and no check of the peer. A second copy of the app, in
   a work profile or under another application id, cannot start its engine while the first runs, and the recorder's
   socket answers whatever process holds its name first.
2. A check of the peer: each socket takes only connections from its own user id (`SO_PEERCRED`), so that no other app
   reaches the engine's regions or the recorder, whatever Android's separation of apps allows. The names stay fixed,
   with the collision of a second copy; a program started from adb's shell, which runs as the shell's user, could no
   longer use the app's engine, as it cannot today in practice either, since the app's files are not the shell's.
3. As 2, with the user id in each name (`soundcardlab-engine-<uid>`): a second copy of the app runs beside the first,
   and no other app can take a name before the app does without knowing its user id. Runs from adb's shell keep
   names of their own.

The recommendation is 3, which closes both points at the cost of a name that the notes and the checks must follow.
