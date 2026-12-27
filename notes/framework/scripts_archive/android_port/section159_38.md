### 159.38 The device selector on Android, as built: the app reports Android's devices of the usable types, and the engine lists them beside the default devices and follows a plug or an unplug within a second

The user chose, of Section 159.34, B for D1, the types that an app can record from or play to; A for D2, the list
following a plug or an unplug within a second; A for D3, the type in words with the product name of a device that is
not built in; and B for D4, no rates. This subsection records how it was built, checked and tried on the phone. The
code's commit names this subsection 159.36, the number it would have had before other notes came first.

**The app.** `SystemReports` registers an `AudioDeviceCallback` on its own thread when the engine starts and
unregisters it at Stop; Android calls it at once with every connected device and then at every change (Section
159.34). At each call it reads `getDevices` for the inputs and for the outputs, keeps the types of D1, names each
device, and reports both lists whole through the bridge's `reportDevices`, as UTF-8 bytes from `String.getBytes`: JNI's
own strings are modified UTF-8, which would write a character beyond the Basic Multilingual Plane, as an emoji in a
Bluetooth device's name, as two three-byte surrogates. While the engine's library is not yet loaded, at the very start
of a run, the report finds no engine and goes out again with the next second's tick.

- The names: the type in words ("Built-in microphone", "Built-in speaker", "Wired headset", "Line in"); for USB,
  Bluetooth, hearing aids and HDMI the product name after a colon, cut at 80 characters, never inside a surrogate
  pair; and where two devices would read the same, a built-in device's address in brackets (a microphone's place on
  the phone, where Android gives one), else AAudio's id. A Bluetooth device's address, its hardware address, is never
  shown.
- The types: those of Section 159.34, D1, B, with the constants that API 36's `android.jar` holds. It has no type for
  LE hearing aids, which Android's online reference lists for a later API, so only the classic hearing aid is offered
  (`javap -constants` of the platform's `android.jar`).

**The engine.** `android_reports.cpp` keeps the two lists under the reports' mutex, each device with its id and its
name, cut at a whole UTF-8 character within 127 bytes, and counts the reports that change either list; a report equal
to the last one counts nothing. `audio_list` gives the default device first, as before, and then the reported devices
with AAudio's id in decimal as the identifier, which `resolve` opens (`AAudioStreamBuilder_setDeviceId`). In the main
loop's one-second block, on the thread that also answers code 63, the engine lists its devices again when the count
has moved, and says so on its console ("devices: listed again after the app's report"). The gateway sends the list
with every state message, and the Settings dialog redraws its dropdowns from it (`device_view` in `gw_core.cpp`,
`showState` in `settings.js`), so the pages needed no change; choosing a device sends its identifier with the mode
shown, on Android as on Windows (`selectedInput` and `selectedOutput` in `settings.js`).

**Interfaces.** interfaces.md, Section 27.7, gives the fourth call, its lines and when the app makes it; Section 17.6
says what Android's list holds.

**Built.** On the Linux test computer, from HEAD with the eight files of the change alone (`send_own_paths_linux.py`),
`build_android.sh --checks` compiled what had changed without a warning, and `build_apk.sh --debuggable` built the
APK; `libengine.so` exports `scm_engine_report_devices`, and the bridge `Java_scm_app_Bridge_reportDevices`. The first
build's bridge was 962,648 bytes against 390,776 before: copying the report into a `std::string` with `resize` had
linked libc++'s `string.cpp` in whole, as `std::to_wstring` among the bridge's symbols showed, with its debug
information, while the bridge's code and data stayed at 174 KB (`llvm-size`). A `std::vector<char>` in its place
brought the bridge back to 390,776 bytes, and the APK to 22,685,695 bytes. The engine's changes lie in files that only
Android's build compiles, or under `__ANDROID__`, so the Linux build is unchanged.

**On the phone.** The APK of the change, installed over the last one with the app's data kept, and the same on the
phone as built (SHA-256), ran one trial, which the user reports ran well. A second after the start the engine listed
its devices again after the app's first report, five in both directions: the two default devices and three that the
app reported, among them the two built-in microphones, AAudio's devices 21 and 22. Chosen in the Settings dialog in
turn, each opened as the device asked, in exclusive mode, and a change of the input's mode to shared kept device 21.
No device was plugged in or out during the run, so the listing again on a change has been seen after the first report
alone. Two lines are to be read with care: a device chosen by its id gives its stream the name "AAudio input 21"
(`audio_open` names it by AAudio's number), not the name that the app reported for it; and after a reopen the gateway
once more attached the input with an empty name, the window of Section 159.32.

**The stream's name, at the user's choice.** After the trial the user chose that a device chosen by its id show the
name that the app reported. `audio_open` now names such a stream with the reported name of the device that AAudio
opened (`AAudioStream_getDeviceId`, looked up in `android_reports_devices`), which is also the name the device list
gives it, so that a name kept in a preset finds the device again, as the default devices' names did already; only
where no report names the device does the stream keep AAudio's number ("AAudio input 21"). Built from HEAD with that
change alone, the engine compiled without a warning; it has not yet run on the phone.

**Still open.** A plug and an unplug, the device in use unplugged among them, once a USB device or a headset is at
hand; and the stream's new name on the phone.
