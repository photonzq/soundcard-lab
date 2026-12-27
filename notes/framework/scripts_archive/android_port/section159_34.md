### 159.34 A device selector on Android: the app lists Android's audio devices for the engine, which opens them by AAudio's id (the design, for the user's decisions)

The user asked for a device selector on Android, expecting it to need the app's Java side. On Android the engine lists
only the default device of each direction, the stand-in of step 1 (`audio_list` in `aaudio_stream.cpp`), although it
already opens any device by AAudio's id, and the pages' dropdowns, the reopening on another device and a lost device
work there as on Windows and Linux. What is missing is the list itself, which only Java can give. This subsection sets
out the design and the choices, which are the user's.

**What exists.** The engine's AAudio backend opens "default" as AAudio's default device and a decimal number as
AAudio's device id (`resolve` and `AAudioStreamBuilder_setDeviceId` in `aaudio_stream.cpp`), which is the id of Java's
`AudioDeviceInfo` (`AAudio.h`, lines 1133 to 1135 [AD59]). The engine writes its device list at start-up and on code
63, and marks the device in use after each reopen; the Settings dialog shows the list in its input and output
dropdowns and sends the chosen identifier with code 60 or 64 (interfaces.md, Section 17.6). A device that goes away
while in use ends its stream as a lost device, which code 60 or 64 opens again or on another device (interfaces.md,
Section 8.12); on Android AAudio's disconnection leads there (`aaudio_stream.cpp`). The pages treat Android's devices
as any others: only the mode words and rules are Android's own (`settings.js`, Section 159.26).

**Only Java lists the devices.** AAudio opens a device by its id but has no call that lists the devices. Java's
`AudioManager.getDevices` lists them, each as an `AudioDeviceInfo` with its id ("The internal device ID"), its type,
its product name ("The human-readable name of the audio device") and its sample rates, where "an empty array indicates
that the device supports arbitrary rates" [AD62]. `registerAudioDeviceCallback` (API 23) tells of every change "to the
set of connected audio devices" [AD62], and Android calls a new callback at once with every connected device: at the
registration `AudioManager` sends "the current list", which reaches `onAudioDevicesAdded` as an addition does [AD61].

**The design.**

- The app: the reporter of Section 159.31 registers a device callback on its own thread when the engine starts and
  unregisters it at Stop. At every call it reads `getDevices` for the inputs and for the outputs, keeps the types of
  the user's choice (D1), names each device (D3), and reports both lists whole through a fourth call that
  `libengine.so` exports, one line per device with its AAudio id and its name.
- The engine: it keeps the two lists beside the volume, under the reports' mutex and with a count of the reports
  (`android_reports.cpp`). `audio_list` gives the default device first, as now, and then the reported devices, each
  with its id as its identifier and its format unknown until a stream opens, as the default's is (Section 159.26). The
  engine lists its devices again when a report has changed the lists (D2), as code 63 does.
- Choosing: "Default input" and "Default output" stay AAudio's default devices, which follow Android's routing, as to
  a headset plugged in; a device chosen by its id keeps the stream on that device, and a device unplugged while in use
  is a lost device, as above. AAudio may open another device than the one asked: "It is possible that you may not get
  the device that you requested" (`AAudio.h`, lines 1137 to 1140 [AD59]); the engine's line names the device that
  AAudio opened (`AAudioStream_getDeviceId`).
- Start-up: the engine lists its devices before the first report reaches it, so that during the run's first second
  the list holds the default devices alone.

**The choices.**

- D1, which devices. A: every device that Android lists for the direction. Choosing one that an app cannot use, the
  telephony's path, the earpiece of calls or the system's remote submix, then opens another device or fails at the
  open. B: the devices an app can record from or play to: built-in microphone and speaker, wired headset and
  headphones, USB devices, Bluetooth (SCO and LE for inputs, A2DP and LE for outputs), hearing aids for outputs, line
  connections, docks and HDMI. B leaves out the telephony, the earpiece, Bluetooth SCO's output, which Android keeps
  for calls, the speaker's "safe" twin for the system's sounds, FM and the FM and TV tuners, the remote submix, the
  bus, IP devices, speaker groups, LE broadcasts and devices of unknown type.
- D2, when the list follows a plug or an unplug. A: the engine lists its devices again as soon as a report has changed
  the lists, so that the dropdowns follow within a second; listing is quick on Android, which probes no formats. B:
  only after the first report and when the page's button asks (code 63).
- D3, the names. A: the type in words, with the product name for a device that is not built in ("USB: " and the
  product name, "Bluetooth: " and the device's name), the built-in ones by their type alone ("Built-in microphone",
  "Built-in speaker"), and the device's address where two devices share a type and a name. B: the product name alone,
  which for a built-in device is the phone's model name.
- D4, the rates. A: each device's rates from `getSampleRates` as its rates in the list, so that the Rate dropdown
  offers them in exclusive mode; they are the rates the device declares, not those that AAudio's exclusive path grants
  at an open. B: not now: the Rate dropdown keeps offering the stream's own rate alone on Android (Section 159.26).

The suggestion, for the user's decision: B for D1, A for D2, A for D3 and B for D4.

**What the list asks.** It asks Android about the phone's audio devices alone, not about other apps. A Bluetooth
device's name, as `getProductName` gives it, goes into the engine's list and onto the pages, as an endpoint's name does
on Windows, and into no note of this plan.

**After the user's choices.** The reporter's callback and the fourth call, the lists in `android_reports.cpp`,
`audio_list` and the listing on a changed report, built on the Linux test computer; then on the phone, the dropdowns
with the devices at hand, a reopen on each, and, where a USB device or a headset is at hand, a plug and an unplug,
the device in use unplugged among them.
