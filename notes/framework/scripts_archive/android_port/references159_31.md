- [AD57] Android Open Source Project, frameworks/base (branch main): `media/java/android/media/AudioManager.java`
  (`getStreamVolumeDb`, line 1329: `IllegalArgumentException` for an invalid stream type, a volume index out of range
  or an invalid output device type; minus infinity for a gain at or below `VOLUME_MIN_DB`, line 1300, -758.0f);
  `services/core/java/com/android/server/audio/AudioService.java` (`getActiveRecordingConfigurations`, line 14220:
  privileged only for the system's uid or `MODIFY_AUDIO_ROUTING`);
  `services/core/java/com/android/server/audio/RecordingActivityMonitor.java` (`getActiveRecordingConfigurations`,
  line 355: every active configuration, anonymized for a client that is not privileged, lines 366 and 367; the same
  for the callbacks, line 247); `media/java/android/media/AudioRecordingConfiguration.java` (`anonymizedCopy`, line
  159: the uid -1 and the package name empty, the session id, the source, the formats, the silencing and the effects
  kept); `core/res/AndroidManifest.xml` (line 6579: `MODIFY_AUDIO_ROUTING`, "Not for use by third-party
  applications.", the protection level `signature|privileged|role`);
  `services/core/java/com/android/server/pm/permission/PermissionManagerServiceImpl.java`
  (`grantRuntimePermissionInternal`, line 1343: a runtime or development permission, line 1405, or a role's permission
  only where `mayManageRolePermission`, line 1660, finds the permission controller's package, else "is managed by
  role", line 1409); read 27 December 2026. https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/
- [AD58] Android Developers, AudioManager reference: `getStreamVolumeDb` (API 28), "Muting is reflected by a value of
  Float.NEGATIVE_INFINITY."; read 27 December 2026.
  https://developer.android.com/reference/android/media/AudioManager
- [AD59] Android Open Source Project, frameworks/av (branch main), `media/libaaudio/include/aaudio/AAudio.h`: line
  1478, "Note that allocating or setting a session ID may result in a stream with higher latency."; lines 1133 to
  1135, a device's ID "could be obtained from the Java AudioManager", whose `getDevices()` gives `AudioDeviceInfo`
  with `getId()`; lines 1137 to 1140, "It is possible that you may not get the device that you requested", the
  actual id then from `AAudioStream_getDeviceId()`; read 27 December 2026. https://android.googlesource.com/platform/frameworks/av/+/refs/heads/main/media/libaaudio/include/aaudio/AAudio.h
- [AD60] Android Open Source Project, packages/modules/Permission (branch main),
  `PermissionController/res/xml/roles.xml`: the only roles that grant `MODIFY_AUDIO_ROUTING` (lines 939 and 987),
  `android.app.role.SYSTEM_AMBIENT_AUDIO_INTELLIGENCE` (line 925) and `android.app.role.SYSTEM_AUDIO_INTELLIGENCE`
  (line 972), each `systemOnly="true"`, `visible="false"` and `exclusive="true"`; read 27 December 2026.
  https://android.googlesource.com/platform/packages/modules/Permission/+/refs/heads/main/PermissionController/res/xml/roles.xml
