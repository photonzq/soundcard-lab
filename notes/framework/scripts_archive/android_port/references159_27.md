- [AD50] Android Open Source Project, bionic (branch main), `libc/`: `SECCOMP_BLOCKLIST_APP.TXT` (line 2, "Note that the
  resultant policy is applied only to zygote spawned processes."; lines 15, 17 and 30, `setgid(gid_t)`, `setuid(uid_t)`
  and `setgroups(int, const gid_t*)` for lp64; line 33, `adjtimex(struct timex*) all`; line 39,
  `syslog(int, char*, int) all`), `SECCOMP_BLOCKLIST_COMMON.TXT` (two entries), `SECCOMP_ALLOWLIST_COMMON.TXT` (line 12,
  `gettid() all`), `SYSCALLS.TXT` (line 258, `__rt_sigprocmask:rt_sigprocmask`, all; line 322,
  `klogctl:syslog(int, char*, int) all`), `seccomp/seccomp_policy.cpp` (`Disallow`, line 108: `SECCOMP_RET_TRAP`) and
  `bionic/syslog.cpp` (`vsyslog`, line 86: the line written with `async_safe_format_log`); read 26 December 2026.
  https://android.googlesource.com/platform/bionic/+/refs/heads/main/libc/
- [AD51] The Linux kernel (branch master): `Documentation/userspace-api/seccomp_filter.rst`, "Return values",
  `SECCOMP_RET_TRAP` ("sending a SIGSYS signal to the triggering task without executing the system call");
  `scripts/syscall.tbl`, the common table of system calls from which arm64 takes its numbers
  (`arch/arm64/kernel/Makefile.syscalls`): line 171, 135 `rt_sigprocmask`, and line 219, 178 `gettid`; read 26
  December 2026. https://github.com/torvalds/linux/tree/master
- [AD52] The Linux man-pages project, signal(7): SIGSYS, action "Core", "Bad system call (SVr4)"; "Core", "Default
  action is to terminate the process and dump core"; read 26 December 2026.
  https://man7.org/linux/man-pages/man7/signal.7.html
- [AD53] LLVM project (branch main): `libcxx/src/verbose_abort.cpp` and `libcxxabi/src/abort_message.cpp` (on bionic,
  "Show error in logcat." through `openlog` and `syslog`); `libcxxabi/src/cxa_guard_impl.h` (`PlatformThreadID`:
  `syscall(SYS_gettid)`); `libunwind/src/UnwindCursor.hpp` (`isReadableAddr`: `syscall(SYS_rt_sigprocmask, ~0, addr,
  nullptr, NSIG / 8)` with an invalid "how", the address unreadable when errno is EFAULT); read 26 December 2026.
  https://github.com/llvm/llvm-project/tree/main
- [AD54] Android Open Source Project, frameworks/base (branch main), `tools/aapt2/cmd/Link.h`, line 314: the switch
  `--debug-mode`, "Inserts android:debuggable="true" in to the application node of the manifest"; read 26 December 2026.
  https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/tools/aapt2/cmd/Link.h
- [AD55] Android Open Source Project, system/core (branch main), `run-as/run-as.cpp`, lines 216 to 218: "Reject any
  non-debuggable package.", `error(1, 0, "package not debuggable: %s", pkgname)`; read 26 December 2026.
  https://android.googlesource.com/platform/system/core/+/refs/heads/main/run-as/run-as.cpp
- [AD56] Android Developers, "Bound services overview": when the last client unbinds, the system destroys the service
  unless it was started with `startService()`; read 26 December 2026.
  https://developer.android.com/develop/background-work/services/bound-services
