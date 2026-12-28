### 159.51 The E2x2 on the test phone ran at 48 kHz only, since the rate lists know no other rate on Android, and the choices for other rates

The user tried the E2x2 on the test phone with the APK of ca140c55 and found it working, but only at 48 kHz: no other
rate was offered. The app's own logs of the two runs (`files/logs/engine.log` and `engine.previous.log`, read with
`run-as`) show both streams on the E2x2 opened in exclusive mode at 48000 Hz, float32, two channels, bursts of 96
frames, with no step of AAudio's time stamps beyond 1.14 ms and no lost packet; the gateway's log names the input
"USB: USB-Audio - E2x2 (48000 Hz, 2 ch)". No other rate was asked for, since none was offered.

**Why only 48 kHz is offered.** The pages' rate list (`settings.js`, the rate lists of interfaces.md, Section 17.6)
holds, in shared mode, the stream's rate alone, since shared mode runs at the system's mixing rate, as on the other
systems; in exclusive mode it holds the rates the device accepts there (the device list's `rates`, from
`DeviceRecord::exclusive_rates`) and the stream's rate. On Android the engine lists no rate a device accepts:
`audio_exclusive_formats` in `aaudio_stream.cpp` gives one entry of unknown rate, channels and format, because AAudio
grants exclusive mode and tells the format only when a stream opens (Sections 159.25 and 159.26). So the exclusive list
holds the one rate the stream opened at, 48000 Hz, the rate AAudio gives when none is asked for. The engine itself asks
AAudio for whatever rate it is given (`AAudioStreamBuilder_setSampleRate`) and reports what AAudio granted, rate and
sharing mode, on its console.

**What Android tells about a device's rates, and what it allows.**

- Java's `AudioDeviceInfo.getSampleRates()` (API 23) gives "an array of sample rates supported by the audio device",
  an empty array meaning that the device supports arbitrary rates
  (<https://developer.android.com/reference/android/media/AudioDeviceInfo>). The app already reports Android's devices
  to the engine by their ids and names (Section 159.38); their rates could come with them.
- An exclusive stream is AAudio's MMAP path. Whether a USB interface's MMAP stream opens at 96 kHz depends on the
  phone's audio HAL; where it does not, AAudio either refuses the rate or falls back to a shared stream, which the
  engine's line shows. This can be told only by a trial on the phone.
- A shared stream at another rate is resampled by Android to the mixer's rate. For playback Android 14 (API 34) lets
  an app set the mixer of a USB device to a format and rate of its own, bit-perfect:
  `AudioManager.setPreferredMixerAttributes`, for `USAGE_MEDIA` and USB devices only, with the permission
  `MODIFY_AUDIO_SETTINGS`, the mixer behaviour `MIXER_BEHAVIOR_BIT_PERFECT` sending the data "as is down to the HAL"
  (<https://developer.android.com/reference/android/media/AudioManager>,
  <https://developer.android.com/reference/android/media/AudioMixerAttributes>). Android offers no counterpart for
  capture.

**The choices for the user.**

1. (a) Exclusive mode offers the device's own rates: the app reports `getSampleRates()` with each device, the engine
   lists them as the device's exclusive rates, and the pages show them for a device chosen in the device list (the
   default devices stay without a list, since the device they reach changes with what is plugged in). A rate that the
   phone's HAL does not open in MMAP shows as AAudio's refusal or as a shared stream on the console. (b) As (a), with
   the engine refusing a rate that AAudio grants only by falling back to shared mode, so that a stream never runs at a
   rate the converter does not run at. (c) Leave 48 kHz.
2. Shared mode at other rates for the output, by Android 14's bit-perfect mixer: (a) not now; or (b) as a later step,
   after a trial of 1 shows what the phone's HAL does.
3. A trial on the phone after 1 is built: the E2x2 opened at 44.1, 96 and 192 kHz in exclusive mode, each direction,
   with the console's lines read for the rate and the sharing mode granted.

**Also in the logs: the mDNS announcement's outcome line did not come.** Both runs' gateway logs have the start line,
'mDNS: announcing "soundcardlab on …" (_http._tcp, port 8765) through Android's responder (NsdManager), by the app',
and, at the end, the app's 'mDNS: "…" is withdrawn from the network', which `onServiceUnregistered` writes; but neither
"is announced on the network" nor "not announced", which `onServiceRegistered` or `onRegistrationFailed` would have
written through `scm_gateway_announce_outcome` (Section 159.37). Whether Android called neither, or the outcome did
not reach the gateway's console, the code does not tell; Android's log for the gateway's own process would, read with
the user's leave.
