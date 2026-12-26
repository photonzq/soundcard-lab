- [AD35] Android Developers, `android.widget.Toast` (reference): LENGTH_LONG as a long period of time with no stated
  duration; toasts from the background rate-limited; two lines from Android 12 (API 31); custom toast views deprecated;
  read 25 December 2026. https://developer.android.com/reference/android/widget/Toast
- [AD36] Android Developers, "Foreground service timeouts": from Android 15 a limit of six hours in 24 hours for the
  `dataSync` and `mediaProcessing` types only, and a shorter one for `shortService`; read 25 December 2026.
  https://developer.android.com/develop/background-work/services/fgs/timeout
- [AD37] Android Developers, "Notification runtime permission": no POST_NOTIFICATIONS needed to start a foreground
  service, which must still post its notification; without the permission the notice shows in the Task Manager, not
  in the notification drawer; read 25 December 2026.
  https://developer.android.com/develop/ui/views/notifications/notification-permission
- [AD38] Android Developers, "Keep the device awake" and its pages on the screen and on wake locks: FLAG_KEEP_SCREEN_ON
  or `keepScreenOn`, only on an activity; wake locks only where nothing else serves, with the WAKE_LOCK permission and
  PARTIAL_WAKE_LOCK; the audio system's own wake lock during playback; read 25 December 2026.
  https://developer.android.com/develop/background-work/background-tasks/awake
- [AD39] Android Developers, "Optimize for Doze and App Standby": Doze for a device left unplugged, stationary and with
  its screen off, suspending network access and ignoring wake locks; the exemption list, whose apps keep the network
  and partial wake locks; the settings intent, and Google Play's limit on asking for the exemption directly; read
  25 December 2026. https://developer.android.com/training/monitoring-device-state/doze-standby
