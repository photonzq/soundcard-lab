# Android's audio stack and platform limits for a port of the engine and the gateway: sourced findings

The record behind plan Section 159 (what of the engine and the gateway carries over to Android). Gathered from the
pages below, read on 25 December 2026; short verbatim quotes (each under 15 words) come only from openly licensed
sources: developer.android.com and source.android.com (CC BY 4.0), and the Android Open Source Project's and Oboe's
source (Apache 2.0). Vendor pages are paraphrased. "AOSP" means android.googlesource.com, branch main unless stated.
Anything without a primary source is marked UNCONFIRMED. Four of the items were checked again against the pages
themselves before the section was written (marked "checked").

## Audio

**1. AAudio, MMAP, the exclusive mode and USB.**
- AAudio is Android 8.0's (API 26) C API: "a new Android C API introduced in the Android O release"; every core
  function is "Available since API level 26" (https://developer.android.com/ndk/guides/audio/aaudio/aaudio,
  https://developer.android.com/ndk/reference/group/audio).
- The MMAP path came with Android 8.1 (API 27); it needs the HAL's `createMmapBuffer` and `getMmapPosition` and an
  MMAP/NOIRQ mix port in `audio_policy_configuration.xml` (https://source.android.com/docs/core/audio/aaudio).
- EXCLUSIVE means "the stream has exclusive access to its audio device"; in exclusive MMAP the client writes the
  memory-mapped buffer directly, past the mixer; in shared MMAP the audio server's mixer uses that buffer. The mode may
  not be granted ("The requested sharing mode may not be available"), so an app reads `getSharingMode` after the open.
  "AAudio will use the legacy AudioFlinger data path if MMAP is not supported" or fails to open
  (source.android.com, above). AOSP's `AudioStreamBuilder.cpp` uses MMAP only for `AAUDIO_PERFORMANCE_MODE_LOW_LATENCY`,
  linear PCM and no session id, and retries a failed MMAP open on the legacy path.
- From API 36 (Android 16), `AAudio_getPlatformMMapPolicy(AAudio_DeviceType, direction)`,
  `AAudio_getPlatformMMapExclusivePolicy`, `AAudio_setMMapPolicy`/`getMMapPolicy` and `AAudioStream_isMMapUsed` are
  declared `__INTRODUCED_IN(36)` in AOSP's `AAudio.h`, with device types including `AAUDIO_DEVICE_USB_DEVICE` (11) and
  `AAUDIO_DEVICE_USB_HEADSET` (22): an app can ask whether the platform supports MMAP, or exclusive MMAP, for USB
  (https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/include/aaudio/AAudio.h).
- No page documents MMAP for USB. AOSP's reference USB policy file defines `usb_device output` and
  `usb_device input` mix ports without flags (no MMAP_NOIRQ) (checked;
  https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/services/audiopolicy/config/usb_audio_policy_configuration.xml),
  and the default AIDL HAL's USB module is the same, one active stream per port
  (https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/audio/aidl/default/Configuration.cpp).
  In the reference implementation USB therefore takes the legacy AudioFlinger path; a vendor's configuration may
  differ.
- The Android 14 CDD, Section 5.10 (pro audio, USB host, no 3.5 mm jack), strongly recommended 8 channels each way at
  96 kHz with 24- or 32-bit samples over USB ([C-SR-6]) "using the AAudio native audio API over the MMAP path"
  ([C-SR-7]); the Android 15 CDD shows both struck out, and Android 16's [C-1-5] asks only for USB latency through
  AAudio's low-latency mode (https://source.android.com/docs/compatibility/14/android-14-cdd, /15/android-15-cdd,
  /16/android-16-cdd).

**2. Sample rates on USB interfaces.**
- From API 23, AudioRecord and AudioTrack take rates up to 192 kHz "with sample rate conversion performed as needed"
  (https://developer.android.com/reference/android/media/AudioFormat). "The framework automatically performs the
  necessary resampling, channel, and format conversion" from the hardware's format to the client's
  (https://developer.android.com/media/platform/sharing-audio-input). `AudioRecordingConfiguration` (API 24) keeps
  the client's format (`getClientFormat()`) apart from the device's (`getFormat()`), its example an app recording at
  44.1 kHz on a device at 48 kHz.
- From Android 10 the hardware's rate can change during a capture when the set of capturing apps changes ("Stream
  properties changed (sampling rate, channel mask, sample format)", sharing-audio-input, above).
- AAudio: `setSampleRate` (API 26), "If an exact value is specified then an opened stream will use that value";
  `AAudioStream_getSampleRate` (API 26) is the app's side; `getHardwareSampleRate` (API 34), "There may be sample rate
  conversions in the Audio framework", returns the hardware's rate (checked); `getHardwareChannelCount` and
  `getHardwareFormat` are API 34 as well.
- No page guarantees that a USB device runs at the app's rate. AOSP's USB profile code probes 96000, 88200, 192000,
  176400, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025 and 8000 Hz, with the comment "AudioPolicyManager may
  not respect this ordering when picking sample rates."
  (https://android.googlesource.com/platform/system/media/+/refs/heads/main/alsa_utils/alsa_device_profile.c).
  `PolicyAudioPort::pickSamplingRate` keeps a profile's highest rate for mixed ports, with a TODO on preferring 96 kHz
  over 192 kHz for USB drivers' stability (not traced for USB capture). UNCONFIRMED: whether the input profile's
  choice prefers an exact match.
- The USB page of source.android.com (https://source.android.com/docs/core/audio/usb) dates from Android 5.0 and
  lists a UAC1 subset up to 48 kHz and two channels; it is stale against the current code, and no current page states
  a maximum. The Android 16 CDD has no USB sample-rate requirement.
- `setSampleRateConversionQuality` is Oboe's, not AAudio's: "If set to None then Oboe will not do sample rate
  conversion", while "the underlying APIs might still do sample rate conversion"; since Oboe 1.9.0, with a rate given,
  a quality other than None and a low-latency stream, Oboe opens the native stream at an unspecified rate and
  resamples itself (https://github.com/google/oboe/blob/main/src/common/QuirksManager.cpp).

**3. Channel counts.**
- Channel index masks came with API 23: "Multichannel AudioRecord sessions should use channel index masks", with a
  four-channel USB device as the example (AudioFormat, above). AAudio's `setChannelMask` is API 32, positional masks
  only; `setChannelCount` (API 26) drops channels beyond the device's when more than two are asked.
- AOSP's `system/audio.h` sets `FCC_LIMIT`, the "maximum PCM channel count supported through the mixing pipeline to
  the audio HAL", to FCC_12 on main and in android12-release (a maker may raise it to FCC_24 or FCC_26, never below
  FCC_8), with `CHANNEL_COUNT_MAX_AAUDIO` equal to it; android11-release has none
  (https://android.googlesource.com/platform/system/media/+/refs/heads/android12-release/audio/include/system/audio.h).
  The USB profile probes channel counts from 24 down and skips those above `FCC_LIMIT`.
- CDD 16, Media Performance Class handhelds: [5.6/H-1-4] "MUST support >= 4 channel USB audio devices."

**4. Input processing.**
- `AAUDIO_INPUT_PRESET_UNPROCESSED` (the input-preset enum is API 28): "Use this preset to obtain an input with no
  effects", no automatic gain control (checked). `setInputPreset` (API 28) defaults to VOICE_RECOGNITION. Java's
  `MediaRecorder.AudioSource.UNPROCESSED` (API 24) "behaves like DEFAULT otherwise", where it is not supported
  (https://developer.android.com/reference/android/media/MediaRecorder.AudioSource).
- CDD 16, Section 5.11, for a device that supports the unprocessed source: support reported through
  `PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED` ([C-1-1]); response within ±10 dB from 100 Hz to 7 kHz, ±20 dB from 5 to
  100 Hz and ±30 dB from 7 to 22 kHz; SNR at least 60 dB, THD below 1 %; [C-1-8] "MUST not have any other signal
  processing"; [C-1-9] any processing disabled and adding no delay. The text speaks of "each microphone" and says
  nothing of USB inputs (UNCONFIRMED whether it applies to them). CDD 5.4.2: VOICE_RECOGNITION disables noise
  reduction and AGC by default.
- Pre-processing is tied to the use case in `/vendor/etc/audio_effects.xml`
  (https://source.android.com/docs/core/audio/implement-pre-processing); an app sees the effects through
  `AudioRecordingConfiguration.getEffects()` and `getClientEffects()` (API 29). AAudio's legacy low-latency input asks
  for `AUDIO_INPUT_FLAG_FAST|RAW`. Processing inside the HAL may be invisible to the framework (UNCONFIRMED).

**5. Bit-perfect.** `AudioMixerAttributes` with `MIXER_BEHAVIOR_BIT_PERFECT` (API 34), "the audio data will be sent as
is down to the HAL", set through `AudioManager.setPreferredMixerAttributes` (needs MODIFY_AUDIO_SETTINGS): only for
`USAGE_MEDIA`, "Currently, only USB device will be allowed", owned by the app's uid; the vendor routes USB to a dynamic
mix port with `AUDIO_OUTPUT_FLAG_BIT_PERFECT`, without volume, rate conversion, effects or mixing; the attribute itself
is optional in Android 14 (https://source.android.com/docs/core/audio/preferred-mixer-attr). Playback only: no
equivalent for capture was found.

**6. Time stamps and glitches** (API 26).
- `getTimestamp(clockid, &framePosition, &timeNanoseconds)` gives the time a frame was played or "was recorded on a
  microphone", on CLOCK_MONOTONIC or CLOCK_BOOTTIME, in the units of `getFramesRead`/`getFramesWritten`; valid only
  while STARTED (else AAUDIO_ERROR_INVALID_STATE, to retry); monotonic. For input, `getFramesWritten` is advanced by
  the endpoint and `getFramesRead` by the app.
- `getXRunCount` counts overruns while recording, but "some INPUT devices may not support this function" and always
  return 0 (checked); AOSP's legacy `AudioStreamRecord::getXRunCount` is `return 0; // TODO implement when
  AudioRecord supports it` (checked;
  https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/src/legacy/AudioStreamRecord.cpp).
- `read` and `write` wait until done or the relative timeout (CLOCK_BOOTTIME); 0 means no wait; a timeout returns 0 or
  a partial count.
- `isClientSilenced()` (API 29): the framework feeds the app silence under the concurrent-capture policy; since
  Android 9 a capture without a foreground component receives silence. Those are zeros, not missing frames.

**7. Thread priority.** The data callback is "called on a real-time thread owned by AAudio"; SCHED_FIFO is not named.
On the MMAP path AOSP's `AudioStream::wrapUserThread` registers the callback thread with the server, and
`SchedulingPolicyService.requestPriority` sets `SCHED_FIFO|SCHED_RESET_ON_FORK` at priority 1 to 3, accepting calls
only from the audio server, the camera server, Bluetooth and the phone
(https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/os/SchedulingPolicyService.java).
On the legacy path AudioFlinger raises a FAST track's client thread to priority 2 (whether USB gets FAST tracks is
UNCONFIRMED and depends on the device); the fast mixer runs SCHED_FIFO without per-track resampling or effects
(https://source.android.com/docs/core/audio/latency/design). An app's own threads have no documented way to
SCHED_FIFO; `THREAD_PRIORITY_AUDIO` (-16) and `THREAD_PRIORITY_URGENT_AUDIO` (-19) are nice values of the normal
scheduler, and "Applications should not normally change to this priority."

**8. Oboe.** Apache-2.0, version 1.11.2 (23 November 2026). AAudio from API 27, OpenSL ES below; `FullDuplexStream`
"can be used to synchronize an input and output stream"; its own resampler; format and channel conversion off by
default; `QuirksManager` workarounds (MMAP input off on some Samsung Exynos builds, MMAP off on Qualcomm SDM8150 up to
Android 9) (https://github.com/google/oboe). Checked in its source on branch main (raw files read whole):
- `AudioStreamBuilder.h`, `setSampleRateConversionQuality`: "If set to None then Oboe will not do sample rate
  conversion." and "But the underlying APIs might still do sample rate conversion"; "Default is
  SampleRateConversionQuality::Medium", which is also the initial value of `mSampleRateConversionQuality` in
  `AudioStreamBase.h`.
- `QuirksManager.cpp`, `isConversionNeeded()`: with a rate given (`getSampleRate() != oboe::Unspecified`), a quality
  other than None and the low-latency performance mode, the native stream is built with `setSampleRate(oboe::Unspecified)`
  ("native API decides the best sample rate") and Oboe converts; the block has no condition on the direction, so it
  holds for input as for output.
- `AudioStreamBuilder.h`, `setDeviceId`: "Note that when using OpenSL ES, this will be ignored", the stream's device id
  then `kUnspecified`.
- `AudioStream.h`: `getXRunCount()` defaults to `Result::ErrorUnimplemented`, with `isXRunCountSupported()` telling
  whether a stream has a count; the headers do not say that `getTimestamp()` or `getFramesRead()` fail on OpenSL ES
  (the earlier note that OpenSL ES has no frame counts or time stamps was not borne out by the headers).

**9. A USB driver of the program's own.** eXtream's USB Audio Player PRO and USB Audio Recorder PRO describe their own
USB driver, which bypasses Android's audio system (Android 3.1 or later, USB host, kernel support for isochronous
transfers), and recording at any rate and resolution the interface offers, up to 18 channels in their example
(https://www.extreamsd.com/index.php/products/usb-audio-player-pro,
https://www.extreamsd.com/index.php/products/usb-audio-recorder-pro; vendor pages, paraphrased). libusb's
`libusb_wrap_sys_device` (from 1.0.23) takes the descriptor of `UsbDeviceConnection.getFileDescriptor()`;
`LIBUSB_OPTION_NO_DEVICE_DISCOVERY` may be needed on Android; libusb's Android README warns this may stop working in
future Android versions (https://libusb.sourceforge.io/api-1.0/group__libusb__dev.html). Android's USB host API
(API 12) offers bulk and control transfers in Java (`UsbRequest`: "bulk and interrupt endpoints") and no isochronous
one; `getFileDescriptor()` is "intended for passing to native code"; `claimInterface(intf, force)` with force "true to
disconnect kernel driver if necessary"; `setInterface` (API 21) selects an alternate setting
(https://developer.android.com/reference/android/hardware/usb/UsbDeviceConnection). Isochronous transfers are thus
possible from native code only (an inference from the API, not stated by Google).

## Platform

**10. Shared memory.** Bionic has no `shm_open` or `shm_unlink`, listed among the functions "either obsolete or
explicitly disallowed by SELinux" (checked; https://android.googlesource.com/platform/bionic/+/main/docs/status.md);
System V `shm*` exists from API 26 but is "disallowed by SELinux". `ASharedMemory_create`, `getSize` and `setProt` are
API 26 (`dupFromJava` API 27); the descriptor goes to another process through Binder (`ParcelFileDescriptor`) or a
Unix-domain socket with SCM_RIGHTS; `setProt` can only remove access
(https://developer.android.com/ndk/reference/group/memory). Apps targeting API 29 cannot use `/dev/ashmem` directly.
`memfd_create` is API 30 (checked).

**11. Native executables.** Android 10 (targetSdk 29 and later): "Untrusted apps that target Android 10 cannot invoke
execve() directly" on files in the app's home directory; "Apps should load only the binary code that's embedded within
an app's APK file." (https://developer.android.com/about/versions/10/behavior-changes-10). The installer copies
`lib/<abi>/lib<name>.so` into `nativeLibraryDir` (with `extractNativeLibs=false` they stay inside the APK); running an
executable named `lib*.so` from there is common practice but no Google page endorses it (UNCONFIRMED). Google Play's
policy: an app may not download executable code from outside Play
(https://support.google.com/googleplay/android-developer/answer/9888379).

**12. Bionic's other calls.** `posix_spawn` API 28; `getifaddrs` API 24 (from Android 11, targetSdk 30, only interfaces
with an IP address, no MAC addresses); `backtrace`, `backtrace_symbols` and `backtrace_symbols_fd` (`execinfo.h`)
API 33 (checked); below that the NDK's unwinder (LLVM's libunwind) offers `_Unwind_Backtrace`.

**13. Foreground services.** From Android 14 (API 34) every foreground service declares a type, with
`FOREGROUND_SERVICE` and the type's own permission
(https://developer.android.com/develop/background-work/services/fgs/service-types): `microphone` needs
FOREGROUND_SERVICE_MICROPHONE and a granted RECORD_AUDIO, and the app "cannot create a microphone foreground service
while your app is in the background"; `mediaPlayback` needs FOREGROUND_SERVICE_MEDIA_PLAYBACK; `connectedDevice`
needs FOREGROUND_SERVICE_CONNECTED_DEVICE and, among others, a call of `UsbManager.requestPermission()`. Apps
targeting 34 or later declare their types in the Play Console as well.

**14. A local HTTP server.** INTERNET "Allows applications to open network sockets." For targetSdk 28 and later the
default network security configuration has `cleartextTrafficPermitted="false"`, which "WebView honors" for apps
targeting API 26 and later, so `http://127.0.0.1` in the app's own WebView needs a configuration that allows it, up to
Android 16; from Android 17 (API 37) an implicit one allows cleartext to localhost
(https://developer.android.com/privacy-and-security/security-config). Chrome is not governed by the app's
configuration (its own behaviour UNCONFIRMED). Other devices on the LAN: for targetSdk 36 or lower the access comes
with INTERNET; for targetSdk 37 and later the runtime permission ACCESS_LOCAL_NETWORK is needed, accepting an incoming
connection included (https://developer.android.com/privacy-and-security/local-network-permission).

**15. mDNS and DNS-SD.** `NsdManager.registerService` is API 16; for targetSdk 37, advertising "always requires the
ACCESS_LOCAL_NETWORK permission" (https://developer.android.com/reference/android/net/nsd/NsdManager).

**16. Files.** Internal storage needs no permission and is closed to other apps; `getExternalFilesDir` needs none from
API 19 and is removed with the app; MediaStore needs no permission for the app's own media from Android 10; the
Storage Access Framework hands out documents and trees (from Android 11 not the storage's root, `Download/` or
`Android/data`), and native code can take a descriptor from `openFileDescriptor(...).detachFd()`; native code opens
the app's own folders by path always, and shared media by path from Android 11 with the permission or ownership
(https://developer.android.com/training/data-storage).

**17. ABI.** arm64-v8a is "Armv8.0 only" in the NDK; "All ARMv8-based ("arm64") Android devices support Neon", enabled
by default (https://developer.android.com/ndk/guides/abis). Google Play wants a 64-bit build of all native code, and
from 1 February 2027 updates for apps targeting Android 15 and later must support 16 KB pages on 64-bit devices
(NDK r28 aligns to 16 KB by default).

**18. Unix-domain sockets without a path** (checked). `android.net.LocalServerSocket` (API 1): "Non-standard class
for creating an inbound UNIX-domain socket in the Linux abstract namespace."; its constructor: "On the Android
platform, the name is created in the Linux abstract namespace (instead of on the filesystem)."
(https://developer.android.com/reference/android/net/LocalServerSocket). `LocalSocketAddress.Namespace` lists
ABSTRACT, "A socket in the Linux abstract namespace", FILESYSTEM, "A socket named with a normal filesystem path.",
and RESERVED, in `/dev/socket`, where "Only the init process may create a socket here."
(https://developer.android.com/reference/android/net/LocalSocketAddress.Namespace). `LocalSocket.getPeerCredentials()`
(API 1) "Retrieves the credentials of this socket's peer.", "Only valid on connected sockets."; `setFileDescriptorsForSend`
"Enqueues a set of file descriptors to send to the peer." and `getAncillaryFileDescriptors` returns those "a peer has
sent through an ancillary message", both API 1, the page pointing to SCM_RIGHTS in `man 7 unix`
(https://developer.android.com/reference/android/net/LocalSocket).

## The three most decisive facts for measurement-grade capture through Android's own stack

1. Neither the rate nor the format is guaranteed: the framework resamples "as needed", the audio policy picks the
   hardware's rate, which can change during a capture when another app captures, and an app can only detect it
   (`getHardwareSampleRate`, API 34; `AudioRecordingConfiguration.getFormat`, API 24). Bit-perfect exists for USB
   playback only.
2. Gap detection is weak on the USB path: without an MMAP port USB takes the legacy path, where AAudio's
   `getXRunCount` for input always returns 0, and the concurrent-capture policy fills silence with zeros rather than
   dropping frames (`isClientSilenced`, API 29); gaps would have to be found from `getTimestamp`'s positions against
   CLOCK_MONOTONIC.
3. The capability depends on the device: six channels fit the default `FCC_LIMIT` of 12 (from Android 12) and the USB
   HAL probes up to 192 kHz, but the CDD guarantees only four-channel USB devices for Media Performance Class
   handhelds, the pro-audio recommendation of eight channels at 96 kHz over MMAP was struck in CDD 15, and UNPROCESSED
   behaves like DEFAULT where it is not supported. API 36 lets an app ask whether USB has MMAP. A USB driver of the
   program's own (libusb with `claimInterface(force)`) bypasses all of it, at the cost of isochronous streaming in
   native code.
