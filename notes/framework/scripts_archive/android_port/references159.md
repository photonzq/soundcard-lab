- [AD1] Android Developers, "AAudio" (NDK guide): AAudio as the C API of Android 8.0 (API 26); the exclusive and the
  shared mode, and a mode not granted; the data callback on a real-time thread owned by AAudio; read 25 December 2026.
  https://developer.android.com/ndk/guides/audio/aaudio/aaudio
- [AD2] Android Open Source Project, "AAudio and MMAP" (source.android.com): the MMAP path from Android 8.1, with the
  HAL's `createMmapBuffer` and `getMmapPosition` and an MMAP port in the audio policy; AAudio's fall-back to the legacy
  AudioFlinger path; read 25 December 2026. https://source.android.com/docs/core/audio/aaudio
- [AD3] Android Open Source Project, `usb_audio_policy_configuration.xml` (frameworks/av, branch main): the mix ports
  `usb_device output` and `usb_device input` without flags, so without MMAP; read 25 December 2026.
  https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/services/audiopolicy/config/usb_audio_policy_configuration.xml
- [AD4] Android Open Source Project, `AAudio.h` (frameworks/av, branch main): the input presets, added in API level 28,
  UNPROCESSED among them, for an input without effects; `AAudio_getPlatformMMapPolicy` and the calls beside it,
  introduced in API 36, with the device type `AAUDIO_DEVICE_USB_DEVICE`; read 25 December 2026.
  https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/include/aaudio/AAudio.h
- [AD5] Android Open Source Project, Android Compatibility Definition Documents for Android 14, 15 and 16: Section 5.10
  of the Android 14 document, [C-SR-6] and [C-SR-7] (eight channels each way at 96 kHz over USB through AAudio's MMAP
  path, strongly recommended for pro-audio devices), struck in the Android 15 document; in the Android 16 document,
  Section 5.6, [5.6/H-1-4] (USB devices of four or more channels on Media Performance Class handhelds), and Section
  5.11 (the unprocessed source, stated for the device's microphones); read 25 December 2026.
  https://source.android.com/docs/compatibility/16/android-16-cdd (and /14/android-14-cdd, /15/android-15-cdd)
- [AD6] Android Developers, `android.media.AudioFormat` (reference): rates up to 192 kHz from API 23, with the
  framework converting the rate where needed; channel index masks for multichannel capture; read 25 December 2026.
  https://developer.android.com/reference/android/media/AudioFormat
- [AD7] Android Developers, "Sharing audio input": the framework's resampling and its conversion of channels and
  format from the hardware's to the app's; from Android 10, a stream's properties changing as other apps capture; read
  25 December 2026. https://developer.android.com/media/platform/sharing-audio-input
- [AD8] Android Developers, NDK reference, Audio (AAudio): `AAudioStreamBuilder_setSampleRate` and
  `AAudioStream_getSampleRate` (API 26); `AAudioStream_getHardwareSampleRate` (API 34, with its note that the framework
  may convert the rate); `AAudioStreamBuilder_setInputPreset` (API 28); `AAudioStream_getTimestamp` (API 26, a frame
  position with its time on CLOCK_MONOTONIC or CLOCK_BOOTTIME); `AAudioStream_getXRunCount` (API 26, with its note that
  some input devices do not support it and always return 0); read 25 December 2026.
  https://developer.android.com/ndk/reference/group/audio
- [AD9] Android Open Source Project, `alsa_device_profile.c` (system/media, branch main): the USB profile's rates
  probed up to 192 kHz, with the remark that the audio policy may not keep their order when it picks one; channel counts
  probed from 24 down, those above `FCC_LIMIT` skipped; read 25 December 2026.
  https://android.googlesource.com/platform/system/media/+/refs/heads/main/alsa_utils/alsa_device_profile.c
- [AD10] Android Open Source Project, `system/audio.h` (system/media, branches android12-release and main):
  `FCC_LIMIT`, the largest channel count through the mixing pipeline to the audio HAL, FCC_12 by default; read
  25 December 2026.
  https://android.googlesource.com/platform/system/media/+/refs/heads/android12-release/audio/include/system/audio.h
- [AD11] Android Developers, `android.media.MediaRecorder.AudioSource` (reference): UNPROCESSED (API 24), which acts as
  the default source where the device does not support it; read 25 December 2026.
  https://developer.android.com/reference/android/media/MediaRecorder.AudioSource
- [AD12] Android Developers, `android.media.AudioRecordingConfiguration` (reference): the client's format beside the
  device's (API 24); the effects on a capture, `getEffects` and `getClientEffects` (API 29); `isClientSilenced`
  (API 29), the framework feeding a capture silence under the policy for concurrent capture; read 25 December 2026.
  https://developer.android.com/reference/android/media/AudioRecordingConfiguration
- [AD13] Android Open Source Project, `AudioStreamRecord.cpp` (frameworks/av, branch main): `getXRunCount()` returns 0,
  with a TODO until AudioRecord supports a count; read 25 December 2026.
  https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/src/legacy/AudioStreamRecord.cpp
- [AD14] Android Open Source Project, "Preferred mixer attributes" (source.android.com): the bit-perfect mixer
  behaviour from Android 14, for media played to a USB device, without volume, rate conversion, effects or mixing; the
  bit-perfect attribute optional for makers; read 25 December 2026.
  https://source.android.com/docs/core/audio/preferred-mixer-attr
- [AD15] Android Open Source Project, `SchedulingPolicyService.java` (frameworks/base, branch main): SCHED_FIFO at
  priority 1 to 3 for the threads the audio server registers, calls accepted only from the audio server, the camera
  server, Bluetooth and the phone; and "Design for reduced latency" (source.android.com): the fast mixer at real-time
  priority, without resampling or effects per track; read 25 December 2026.
  https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/os/SchedulingPolicyService.java,
  https://source.android.com/docs/core/audio/latency/design
- [AD16] Android Developers, `android.os.Process` (reference): THREAD_PRIORITY_AUDIO and THREAD_PRIORITY_URGENT_AUDIO,
  priorities of the normal scheduler that applications should not normally take; read 25 December 2026.
  https://developer.android.com/reference/android/os/Process
- [AD17] libusb, API reference, "Device handling and enumeration": `libusb_wrap_sys_device` (from libusb 1.0.23) and
  the option `LIBUSB_OPTION_NO_DEVICE_DISCOVERY`; and libusb's README for Android (`android/README` in libusb's
  source), which warns that wrapping a descriptor may stop working in a later Android version; read 25 December 2026.
  https://libusb.sourceforge.io/api-1.0/group__libusb__dev.html
- [AD18] Android Developers, `android.hardware.usb.UsbDeviceConnection` and `UsbRequest` (reference): the descriptor
  for native code (`getFileDescriptor`), `claimInterface` with force, `setInterface` (API 21), and transfers on bulk,
  control and interrupt endpoints only; read 25 December 2026.
  https://developer.android.com/reference/android/hardware/usb/UsbDeviceConnection
- [AD19] eXtream Software Development, product pages of USB Audio Player PRO and USB Audio Recorder PRO: a USB driver
  of the apps' own that bypasses Android's audio system, and recording at the rates, resolutions and channel counts the
  interface offers (vendor pages, paraphrased); read 25 December 2026.
  https://www.extreamsd.com/index.php/products/usb-audio-player-pro,
  https://www.extreamsd.com/index.php/products/usb-audio-recorder-pro
- [AD20] Google, Oboe (Apache-2.0, version 1.11.2): AAudio from API 27 and OpenSL ES below it, `FullDuplexStream`, a
  resampler of its own (`setSampleRateConversionQuality`) and the workarounds of `QuirksManager` for particular phones;
  read 25 December 2026. https://github.com/google/oboe
- [AD21] Android Open Source Project, bionic, `docs/status.md` (branch main): `shm_open` and `shm_unlink` among the
  functions left out as obsolete or forbidden by SELinux; `getifaddrs` from API 24, `<spawn.h>` from API 28,
  `memfd_create` from API 30, and `backtrace` with `backtrace_symbols` (`<execinfo.h>`) from API 33; read 25 December
  2026. https://android.googlesource.com/platform/bionic/+/main/docs/status.md
- [AD22] Android Developers, NDK reference, Memory (`ASharedMemory`): `ASharedMemory_create` (API 26), its descriptor
  passed to another process through Binder or a Unix-domain socket (SCM_RIGHTS), and `ASharedMemory_setProt`, which can
  only remove access; read 25 December 2026. https://developer.android.com/ndk/reference/group/memory
- [AD23] Android Developers, `android.net.LocalServerSocket`, `LocalSocketAddress.Namespace` and `LocalSocket`
  (reference, API 1): a listening socket in Linux's abstract namespace; the namespaces ABSTRACT, FILESYSTEM and
  RESERVED; the peer's credentials (`getPeerCredentials`); descriptors sent and received with the data
  (`setFileDescriptorsForSend`, `getAncillaryFileDescriptors`); read 25 December 2026.
  https://developer.android.com/reference/android/net/LocalServerSocket,
  https://developer.android.com/reference/android/net/LocalSocket
- [AD24] Android Developers, "Behavior changes: apps targeting Android 10": no `execve()` of files in the app's home
  folder for an app that targets Android 10 or later; read 25 December 2026.
  https://developer.android.com/about/versions/10/behavior-changes-10
- [AD25] Android Developers, "Foreground service types": from Android 14 a declared type with its permission;
  `microphone` with RECORD_AUDIO granted, not started while the app is in the background; `connectedDevice` after
  `UsbManager.requestPermission()`; read 25 December 2026.
  https://developer.android.com/develop/background-work/services/fgs/service-types
- [AD26] Android Developers, "Network security configuration": cleartext traffic not permitted by default for apps
  that target API 28 or later, which WebView honours; from Android 17 an implicit permission for localhost; read
  25 December 2026. https://developer.android.com/privacy-and-security/security-config
- [AD27] Android Developers, "Local network permission": ACCESS_LOCAL_NETWORK for apps that target Android 17,
  incoming connections included; read 25 December 2026.
  https://developer.android.com/privacy-and-security/local-network-permission
- [AD28] Android Developers, `android.net.nsd.NsdManager` (reference): DNS-SD over mDNS, `registerService` (API 16);
  read 25 December 2026. https://developer.android.com/reference/android/net/nsd/NsdManager
- [AD29] Android Developers, "Data and file storage overview": the app's own storage without a permission, MediaStore
  and the Storage Access Framework for shared storage, and what native code opens by path; read 25 December 2026.
  https://developer.android.com/training/data-storage
- [AD30] Android Developers, "Android ABIs" (NDK guide): arm64-v8a as Armv8.0, NEON on every arm64 device and enabled
  by default; read 25 December 2026. https://developer.android.com/ndk/guides/abis
