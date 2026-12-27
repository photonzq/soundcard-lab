- [AD49] Android Open Source Project, frameworks/base (branch main),
  `services/core/java/com/android/server/am/ActivityManagerConstants.java`: the defaults by which Android restarts a
  killed service, DEFAULT_SERVICE_RESTART_DURATION 1 s, DEFAULT_SERVICE_RESET_RUN_DURATION 60 s ("How long a service
  needs to be running until it will start back at SERVICE_RESTART_DURATION after being killed"),
  DEFAULT_SERVICE_RESTART_DURATION_FACTOR 4 (for "each time a service is killed before it has run for
  SERVICE_RESET_RUN_DURATION") and DEFAULT_SERVICE_MIN_RESTART_TIME_BETWEEN 10 s; read 26 December 2026.
  https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/am/ActivityManagerConstants.java
