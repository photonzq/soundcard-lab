- [AD44] Android Open Source Project, logd, `LogPermissions.cpp` and `LogReader.cpp` (system/logging, branch main): a
  reading client counts as privileged when its user, its group or one of its supplementary groups is root, system or
  log (`clientHasLogCredentials`); the security buffer only for the system user; a client without those credentials,
  by the code's own comment, reads only its own log data; privileged clients with an app's user id pass a user-consent
  step, and those below the first app id are exempt; read 26 December 2026.
  https://android.googlesource.com/platform/system/logging/+/refs/heads/main/logd/LogPermissions.cpp
