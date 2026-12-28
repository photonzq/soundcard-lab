### 159.54 Android's rate lists from what Android tells about each device, as built: the app reports a device's rates, and the rate list offers them in exclusive mode

The user asked how the rate lists of Section 159.51's choice 1 would be built, and whether the device can be asked; it
can, from Java only, since the NDK has no call that lists a device's rates. On the answer the user asked for it to be
built. This subsection records what Android tells, what was built (dd09635d) and how it was checked. Of 1 (a) and
1 (b) the user chose (a): a rate that AAudio grants only by falling back to shared mode is reported, on the backend's
line, not refused, since the case may not arise on real phones ("it's fine just report it").

**What Android tells about a device.** `AudioManager.getDevices()` lists the input and output devices, and each
`AudioDeviceInfo` gives `getSampleRates()` (API 23), "an array of sample rates supported by the audio device", an empty
array meaning arbitrary rates; `getChannelCounts()` and `getEncodings()` (API 23); and `getAudioProfiles()` (API 31),
each `AudioProfile` an encoding with "an array of sample rates that are associated with the encoding format"
(<https://developer.android.com/reference/android/media/AudioDeviceInfo>,
<https://developer.android.com/reference/android/media/AudioProfile>). For a USB interface Android fills them from what
the interface declares to its USB audio layer.

**What was built.**

- The app's device report (Section 159.38; `SystemReports.java`) gives each device a third field, after a second tab:
  the rates of its audio profiles for the PCM encodings (16-bit, packed 24-bit and 32-bit integers, float) from API 31,
  else those of `getSampleRates()`, in decimal, sorted and separated by commas; empty where Android lists none, which
  means any rate.
- The engine (`android_reports.cpp`) keeps them with the device as bits of `kDeviceRates` (44.1 to 384 kHz,
  `device_list.h`), leaving out other rates and anything not a number; a line without the field, as the earlier app
  sent, lists none; a change of the rates alone counts as a change of the devices, so that the engine lists them again.
- `audio_exclusive_formats` (`aaudio_stream.cpp`) gives a reported device's rates, one entry each of unknown channels
  and format, so that the device list's exclusive rates (`DeviceRecord::exclusive_rates`, interfaces.md, Section 17.6)
  hold them and the pages' rate list offers them in exclusive mode, with no change to the pages. The default devices,
  which reach whatever device is plugged in, and a device that lists none of the rates keep their entry of unknown rate,
  so their list holds the stream's rate alone, as before; a device is chosen by name in the device list (Section
  159.38) to see its rates.
- interfaces.md, Section 27.7, describes the field.

Whether AAudio's MMAP path opens at a listed rate on the phone's HAL still shows only when the stream opens, on the
backend's line, which says the rate and the sharing mode granted.

**The checks.** On the Linux test computer the Android build and the APK, from HEAD with these files, gave no compiler
warning and no note from javac. `device_rates_parse_check.cpp` (in this archive), compiled there against
`android_reports.cpp`, passed its 9 checks: six rates of 44.1 to 192 kHz became bits 0 to 5 with the name kept whole;
48 kHz alone bit 1; an empty field and a line without one none; 8000 Hz and "abc" left out and 384 kHz kept; and a
change of the rates alone counted as one change. Nothing has run on the phone: what the test phone reports for the
E2x2, and which rates AAudio then opens in exclusive mode, are for the next trial (Section 159.51, choice 3).
