**Fault 4 probed further.** A second probe, `scripts_archive/crash_abort/crash_abort_probe.cpp`, ends a program in six
ways with the report built in as the programs install it. On Windows the report covered only the hardware fault; every
way that goes through the C runtime's own ending was silent. On Linux every way was reported, since each ends in a
signal the report handles. The outputs are in `research_records/crash_abort/crash_abort_probe_output.txt`.

| Ending | Windows: report, exit code | Linux: report, status |
|---|---|---|
| A null pointer written | yes, 0xC0000005 | yes (SIGSEGV), 139 |
| `abort()`, as `assert()` and the runtime's fatal paths call it | no, 0xC0000409 | yes (SIGABRT), 134 |
| An exception thrown out of a `noexcept` function, which calls `terminate()` at once | no, 0xC0000409 | yes (SIGABRT), 134 |
| An exception escaping a `std::thread`'s function, which calls `terminate()` | no, 0xC0000409 | yes (SIGABRT), 134 |
| A pure virtual function called from a constructor | no, 0xC0000409 | yes (SIGABRT), 134 |
| A C library call with an invalid argument (`fclose` of a null file) | no, 0xC0000409 | yes (SIGSEGV), 139 |

The reason on Windows is that the C runtime ends these through its fail-fast, which ends the process at once with
0xC0000409, past every exception filter. `abort()` calls a SIGABRT handler first when one is set, and `terminate()` and
the default handling of a pure virtual call both end in `abort()`. The invalid-argument handling goes to the fail-fast
directly, unless an invalid-parameter handler is set. The probe, run again with a plain SIGABRT handler and an
invalid-parameter handler that each write one line, showed the SIGABRT handler running in the four cases that end in
`abort()` and the invalid-parameter handler in the fifth, with every exit code still 0xC0000409. Each of these can
therefore be reported from inside the process before the fail-fast:

- **A SIGABRT handler** (`signal(SIGABRT, …)`) catches `abort()`, `terminate()` and the pure virtual call. It captures
  the current context with `RtlCaptureContext`, writes the report and the stack walk from there (the first frames are
  the C runtime's `abort` and `raise`, then the caller), and returns. `abort()` then ends the process as before, so the
  exit code stays 0xC0000409.
- **An invalid-parameter handler** (`_set_invalid_parameter_handler`) catches the invalid argument. It writes the
  report and then calls `abort()`, so that the program ends as it did, rather than going on with the call's error
  return.
- **A terminate handler** (`std::set_terminate`) would add the exception's type and message, which Windows does not
  print, as the C++ runtime on Linux does, before calling `abort()`.
- **Heap corruption and the stack cookie's check** (`/GS`) use the fail-fast without any handler, and stay without a
  report from inside the process. Windows Error Reporting's local dumps, a setting in the registry, can catch them from
  outside.

On Linux one small flaw shows: for SIGABRT the report's "address" is not an address. The kernel fills that field only
for faults; for a signal that a process sends, as `abort()` does, the same bytes hold the sender's process and user IDs
(0x3e8000ea859 is user 1000 and process 0xea859). The address could be written for SIGSEGV, SIGBUS, SIGFPE and SIGILL
alone, with the sending process named for a sent signal. An overflow of a thread other than the main one remains
unreported on Linux, as above.
