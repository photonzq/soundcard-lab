### 159.31 The app's half of the reports of Section 159.28, written: the output's volume reported once a second, and the input's effects left unknown on Android, by the user's choice, since Android gives them only together with every app's recordings

The user asked this session to write the app's half of the reports that Section 159.28 added to the engine
(interfaces.md, Section 27.7). This subsection records how the app reads the output's volume and reports it, and why
it does not report the input's effects: Android gives the effects on a capture only together with the recordings of
every app on the phone, which the user's rule for the phone concerns (Section 159.27). Put to the user again with that
fact in view, the way of finding the engine's own capture became the user's choice to leave the effects unknown.

**The bridge's three calls.** `Bridge.reportOutputVolume`, `Bridge.reportInputEffects` and `Bridge.outputDeviceId`
(`scm_bridge.cpp`) find the engine's three exports as `Bridge.stop` finds the stop, in the engine's library already
loaded in the calling process (`dlopen` with `RTLD_NOLOAD`), so that they do nothing in another process or before the
engine has started. The engine keeps the reports in storage of its own that lasts as long as the process
(`android_reports.cpp`), so that a call at any time of the run, after its end included, is safe.

**The reporter.** `SystemReports` runs on a thread of its own in the engine's process. Once a second it asks the
engine for the AAudio device of its output, looks for the output device of that id among those that Android lists
(`AudioManager.getDevices`), and reports the media stream's index over its largest index (`getStreamVolume`,
`getStreamMaxVolume`), Android's mute of the stream (`isStreamMute`), and the stream's level in dB on that device's
type (`getStreamVolumeDb`, API 28). Without an open output, or without a device of that id, it reports the volume
unknown. `getStreamVolumeDb` throws for a device type that Android gives no volume for, or an index out of range,
which the reporter takes as unknown, and it gives minus infinity for a gain at or below Android's floor of −758 dB
(`VOLUME_MIN_DB` [AD57]; "Muting is reflected by a value of Float.NEGATIVE_INFINITY" [AD58]). The reporter gives that
floor in its place: the pages' JSON has no infinity, so the gateway would write null (`json.cpp`), and the calibration
page shows a level that is not finite as "not readable" but a level below −120 dB as "slider at 0" (`calibration.js`),
which is what it is. The volume asks Android about the device and its media stream only, not about any other app.

**Started and stopped with the engine.** The engine's service starts the reporter when it starts the engine, and
stops it on both ends of a run: at Stop, before the engine's stop, and first thing once the engine has returned by
itself, as from the page's Shutdown in the second trial of Section 159.27. Like the run, the reporter is kept per
process.

**Android gives the effects only together with every app's recordings.** The effects on a capture lie in its
recording configuration, and Android gives an ordinary app the configurations of every recording on the phone.
`getActiveRecordingConfigurations` counts as privileged only the system or an app that holds `MODIFY_AUDIO_ROUTING`
(`AudioService.java`), and for any other client `RecordingActivityMonitor` copies each active configuration with
`anonymizedCopy`, which hides the client's uid and package name but keeps its session id, its audio source, its
formats, whether it is silenced and its effects; the recording callback is given the same copies [AD57]. Every way of
reading the engine's effects therefore has the app receive the recordings of the other apps on the phone, without their
names.

**The choices for the effects.**

- A, the user's choice in Section 159.28: keep the configurations whose audio source is one of the engine's two
  presets, `UNPROCESSED` or `VOICE_RECOGNITION`. A capture of another app with the same preset, a voice assistant or
  dictation with `VOICE_RECOGNITION`, would then count as the engine's: its effects and its silencing would be
  reported, and shown on the page, as those of the engine's input.
- B, by the session id: the engine opens its input with a session id (`AAudioStreamBuilder_setSessionId`) and reports
  it, and the reporter keeps only the configuration of that id. It finds the engine's own capture and no other; the
  other apps' entries still reach the app's process and are dropped there, kept nowhere. AAudio notes that "allocating
  or setting a session ID may result in a stream with higher latency" [AD59], which a measurement of the latency would
  show.
- C, no effects on Android: the app never asks for the recording configurations, and the effects stay unknown on
  Android, as from adb's shell.

**The privilege that would show each recording's app is not open to the app.** The user asked whether the app could
hold `MODIFY_AUDIO_ROUTING`, with which `getActiveRecordingConfigurations` gives the configurations whole. It cannot.
Android declares that permission "Not for use by third-party applications", with the protection level
`signature|privileged|role` (`core/res/AndroidManifest.xml` [AD57]), so that only an app signed with the platform's
key, a privileged app of the system image, or the holder of a role that grants it can have it; and the only roles that
grant it, `SYSTEM_AUDIO_INTELLIGENCE` and `SYSTEM_AMBIENT_AUDIO_INTELLIGENCE`, are for the system alone and not shown to
the user [AD60]. Nor can adb grant it: `pm grant` grants a runtime or a development permission, and a permission that
a role manages only to the permission controller (`grantRuntimePermissionInternal` and `mayManageRolePermission` in
`PermissionManagerServiceImpl.java` [AD57]), so that it ends with "is managed by role". And an app that does hold it
receives every recording with its uid and package name, which tells it more about the other apps, not less; finding
the engine's own capture exactly needs only the session id of B.

A conflicts with the rule of Section 159.27, since it may report another app's data as the engine's. B and C keep it
in the sense that nothing about another app is kept, reported or shown, and only C asks Android nothing about other
apps at all.

**The user's choice: C.** With these facts, and with the privilege out of reach, the user chose to leave the effects
as they are: the app does not ask Android for recording configurations, and on Android the engine's input's effects
stay unknown, as from adb's shell. This replaces the choice A of Section 159.28, which was made before the facts above
were known. The bridge's `reportInputEffects` stays, unused, so that B would need only the engine's session id and the
reporter's part; interfaces.md, Section 27.7, says that the app reports no effects.

**Built.** On the Linux test computer, from HEAD with the four files of this change alone (`send_own_paths_linux.py`),
`build_android.sh --checks` had nothing to recompile, and `build_apk.sh --debuggable` built an APK of 22,669,311 bytes
without a warning; the bridge exports its three new calls, and the dex holds `SystemReports`. `seccomp_scan.py` finds
in the four libraries the same names as in Section 159.27 and no other, and the raw `syscall` calls are still only
gettid and `rt_sigprocmask`. Read through, the chain from Android to the page is whole: the engine polls the output's
volume once a second on every platform (`engine_main.cpp`), it hands the reporter the device that AAudio opened
(`AAudioStream_getDeviceId`, `aaudio_stream.cpp`), whose id AAudio documents as the id of Java's `AudioDeviceInfo`
from `AudioManager.getDevices()` [AD59], and the gateway gives the volume to the calibration page's volume line
(`gw_core.cpp`, `calibration.js`). javac notes, as in every build of the app so far, that `MainActivity.java` uses a
deprecated API: `WindowInsets.getSystemWindowInsetLeft`, `Top`, `Right` and `Bottom`, which Android deprecated in API
30 in favour of `getInsets` with `Type.systemBars()`, an API that the phones of API 28 and 29 lack.

**On the phone, with the log changes of Section 159.29.** The APK of this change, installed over the last one with the
app's data kept, and the same on the phone as built (SHA-256), ran one trial. The user started the engine, opened the
calibration page, moved the media volume by hand, reopened the output and the input in shared mode, played a tone,
and stopped with the app's Stop. The page's volume line followed the media volume, and at zero it read "Input: not
readable; Output: slider at 0, muted": an input has no volume that an app can read, and at zero Android's minus
infinity reached the page as the floor of −758 dB, with Android's mute. The log changes behaved as built: at the
Start, the last run's logs were kept as `engine.previous.log` and `gateway.previous.log`; each object's name carried
its process ("7bcc330 in process 29419"); the Stop reached the object that had started the engine and wrote its four
steps, the gateway first, the gateway ended, the engine's stop called, the engine stopped; and the gateway ended
without the line of a destroyed object. After the run none of the app's processes was left. Since this Stop reached
the object that had started the engine, the trial did not repeat the first trial's failure (Section 159.27), whose
cause stays unknown; the lines are in place for the next time.

**Two things seen on the engine's side.** After the input's reopen in shared mode the gateway attached the input
stream with an empty name ("input stream attached:  (48000 Hz, 2 ch)", where the first open gave "Default input"), and
the shared output's latency from the engine's write to the device was 206 ms on average, 106 ms of it after AAudio's
buffer, against 36 ms in exclusive mode. Both are passed to the session that keeps the engine's AAudio side.

**The javac note, since removed.** The inset listener of `MainActivity.java` already read the insets with `getInsets`
from API 30 on; the four old calls ran only on API 28 and 29, which have no other. They now lie in a method of their
own, `systemWindowInsets`, that suppresses their deprecation warning, so that the note is gone, javac with
`-Xlint:deprecation` reports nothing over the app's sources, and the behaviour is unchanged.

**Still open.** The cause of the first trial's Stop that did nothing (Section 159.27).
