### 159.28 The output's volume and the input's effects on Android: the app reports what only Java can read, and the engine takes it as it takes Windows'

The user asked for the volume reading and the effects refresh to be wired up on Android, stand-ins since step 1
(Section 159.11). The volume matters for every absolute level: the exclusive output of the test phone carried the media
volume, 0.1409 or −17 dB (Section 159.15), which the engine did not know, so that a calibration made at one volume
would silently be wrong at another, where on Windows the calibration page warns (interfaces.md, Section 22.1). The
effects matter for what the input measures. This subsection records the design, the engine's side as built, the side
of the app's Java that is still to be written with the app's session, and one choice that is the user's.

**Why the app reports them.** AAudio has no call for a stream's volume or effects [AD46]; Android gives both to Java
only. `AudioManager` gives the media stream's volume, `getStreamVolume` and `getStreamMaxVolume`, `isStreamMute`
(API 23), and `getStreamVolumeDb` for a stream's index on a type of output device (API 28), so the level depends on the
device the output plays on. Android's recording configuration gives the effects on a capture, `getEffects` and
`getClientEffects`, and `isClientSilenced`, the framework feeding a capture silence under its policy for concurrent
capture (all API 29) [AD12]. The engine runs in the app's process as a library (Section 159.10), so the app can call
into it.

**The engine's side, as built.** `android_reports.cpp` keeps the app's latest reports under a mutex, and
`libengine.so` exports three calls for them beside `scm_engine_stop` (`engine_main.cpp`; interfaces.md, Section
27.7): `scm_engine_report_output_volume(known, mute, db, scalar)`, `scm_engine_report_input_effects(known, tags,
silenced)`, with the tags `aec`, `ns`, `agc` and `other`, and `scm_engine_output_device_id()`, AAudio's device id of
the engine's open output, which the AAudio backend records at the output's open and clears at its close, so that the
app reads the volume for that device's type.

- `audio_volume_read` gives the output's reported volume, which the engine reads once a second into the stream status
  as it reads Windows' endpoint volume, with `hardware` 0, since Android applies the volume in its mixer or, for an
  exclusive stream, in AAudio's client. An input has no volume that an app can read on Android and stays unknown.
- `audio_effects_refresh` gives a shared input the reported effects, as the bits of the effect lists (bits 0, 1, 2 and
  31: echo cancellation, noise suppression, gain control, another effect), each effect on also one that the stream
  does not switch off, since the engine switches none; the engine calls it once a second and writes the event of
  changed effects when they change, as on Windows.
- Where Android starts or stops silencing the input, the engine's console says so, since a silenced input delivers
  zeros that nothing in the samples tells apart from a quiet room.
- From adb's shell nobody reports, and the volume and the input's effects stay unknown, as before.

The main page's Input panel shows Android's effects where they are known: "Android applies … to this input" in the
warning, or "No effect is on." on the mode's line; where they are not known it adds nothing, as before.

**The app's side, to be written with the app's session.** The bridge (`android/jni/scm_bridge.cpp`) gains three JNI
calls that find the engine's exports with `dlsym`, as it finds `scm_engine_stop`; a class of the app reads, once a
second while the engine runs, the media volume for the type of the device whose `AudioDeviceInfo.getId()` equals the
engine's output device, and the effects and the silencing from the recording configurations (from API 29, below which
it reports the effects as unknown); the engine's service starts it after the engine and stops it before. The app's
files are the app's session's, which had uncommitted work in them, so this part waits for its agreement.

**The user's choice: the app picks the engine's own capture by its input preset.**
`getActiveRecordingConfigurations` returns "the current active audio recording configurations of the device", other
apps' captures among them, so the app has to pick the engine's. Of the two ways put to the user, the user chose the
first:

- A, by the input preset, as chosen: the configurations whose `getClientAudioSource` is one of the engine's two
  presets, the unprocessed one or voice recognition. The stream stays as it is; another app capturing at the same time
  with the same preset would add its effects to the engine's, and under the policy for concurrent capture Android would
  then likely silence one of the two, which the console's line would show.
- B, by AAudio's session id, kept for the case that a mix-up shows: the engine would ask AAudio to allocate a session
  id for its shared input (`AAudioStreamBuilder_setSessionId` with `AAUDIO_SESSION_ID_ALLOCATE`, API 28) and export
  it, and the app would take the configuration whose `getClientAudioSessionId` equals it. The match would be exact, but
  the NDK reference warns that "allocating or setting a session ID may result in a stream with higher latency" [AD46].

**The checks.** The engine's side (770b26aa) built for Android on the Linux test computer without a warning,
`libengine.so` exporting the three calls. On Linux the same tree passes all its checks, the 11 engine diagnostics, the
43 gateway check programs and the 32 page checks, `page_logic_check` with three new checks of Android's effects among
them, and the files it recompiled gave no warning. Both trees were HEAD with only the change's files from the worktree
(`sync_files_linux.sh`), since the app's session had uncommitted work in it. Nothing of it has run on the phone, which
needs the app's side.
