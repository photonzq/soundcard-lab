- [AD63] Android Developers: "JNI tips", section "UTF-8 and UTF-16 strings" ("Data passed to NewStringUTF must be in
  Modified UTF-8 format."; "you cannot pass arbitrary UTF-8 data to JNI and expect it to work correctly"; "CheckJNI
  ... scans strings and aborts the VM if it receives invalid input") and section "Extended checking" ("UTF-8: passing
  an invalid Modified UTF-8 byte sequence to a JNI call."; "You can also set the android:debuggable attribute in your
  application's manifest to turn on CheckJNI just for your app."); read 27 December 2026.
  https://developer.android.com/training/articles/perf-jni
- [AD64] Linux man-pages 6.20, unix(7) (dated 8 February 2026), "Ancillary messages", `SCM_RIGHTS`: "If the buffer
  used to receive the ancillary data containing file descriptors is too small (or is absent), then the ancillary data
  is truncated (or discarded) and the excess file descriptors are automatically closed in the receiving process.";
  read 27 December 2026. https://man7.org/linux/man-pages/man7/unix.7.html
- [AD65] Android Developers: "Notification runtime permission", section "Effects on newly-installed apps" ("If a user
  installs your app on a device that runs Android 13 or higher, your app's notifications are off by default.") and
  section "Exemptions" ("if the user denies the notification permission, they still see notices related to foreground
  services in the Task Manager but don't see them in the notification drawer."); read 27 December 2026.
  https://developer.android.com/develop/ui/views/notifications/notification-permission
- [AD66] Android Developers: "Support 16 KB page sizes", section "Compile your app using 16 KB ELF alignment" ("NDK
  version r28 and higher compile 16 KB-aligned by default."; for r27 and lower the linker flags
  `-Wl,-z,max-page-size=16384` and `-Wl,-z,common-page-size=16384`) and section "Fix code and resolve runtime issues"
  ("On NDK r27, PAGE_SIZE is undefined on 64-bit ABIs only when __BIONIC_NO_PAGE_SIZE_MACRO is defined (directly or by
  enabling ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES in CMake ..."); read 27 December 2026.
  https://developer.android.com/guide/practices/page-sizes
- [AD67] Android Developers: the `MediaRecorder.AudioSource` reference (`UNPROCESSED`, API 24: "Microphone audio
  source tuned for unprocessed (raw) sound if available, behaves like DEFAULT otherwise.") and the `AudioManager`
  reference (`PROPERTY_SUPPORT_AUDIO_SOURCE_UNPROCESSED`: "Used as a key for getProperty(String) to determine if the
  unprocessed audio source is available and supported with the expected frequency range and level response."); read
  27 December 2026. https://developer.android.com/reference/android/media/MediaRecorder.AudioSource
