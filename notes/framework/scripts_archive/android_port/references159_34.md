- [AD61] Android Open Source Project, frameworks/base (branch main), `media/java/android/media/AudioManager.java`:
  `registerAudioDeviceCallback` (line 8154) calls `broadcastDeviceListChange_sync` (line 8369) with the new callback's
  handler, which sends it every connected device ("This is the callback for the registration, so send the current
  list", line 8380); `MSG_DEVICES_CALLBACK_REGISTERED` and `MSG_DEVICES_DEVICES_ADDED` both call `onAudioDevicesAdded`
  (lines 10403 to 10406); read 27 December 2026.
  https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/media/java/android/media/AudioManager.java
- [AD62] Android Developers: the `AudioDeviceInfo` reference (`getId`, "The internal device ID."; `getProductName`,
  "The human-readable name of the audio device."; `getSampleRates`, "Note: an empty array indicates that the device
  supports arbitrary rates."; the `TYPE_` constants and their descriptions), the `AudioManager` reference
  (`registerAudioDeviceCallback`, API 23, "Registers an AudioDeviceCallback object to receive notifications of changes
  to the set of connected audio devices.") and the `AudioDeviceCallback` reference (`onAudioDevicesAdded`, "Called by
  the AudioManager to indicate that one or more audio devices have been connected."); read 27 December 2026.
  https://developer.android.com/reference/android/media/AudioDeviceInfo
