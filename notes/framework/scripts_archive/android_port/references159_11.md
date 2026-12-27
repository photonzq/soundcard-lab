- [AD41] LLVM, "libc++ C++20 Status" and "libc++ C++17 Status": P0718R2 (atomic `shared_ptr`) listed without a
  status, P0355R7 (calendars and time zones, which brings `clock_cast`) as partial, and P0226R1 (the mathematical
  special functions) as in progress; read 26 December 2026. https://libcxx.llvm.org/Status/Cxx20.html and
  https://libcxx.llvm.org/Status/Cxx17.html
- [AD42] ISO C++ working draft, [time.clock.file.members] (30.7.6.2): the type `file_clock` provides exactly one of two
  sets of conversions, `to_sys` and `from_sys` or `to_utc` and `from_utc`; read 26 December 2026.
  https://eel.is/c++draft/time.clock.file.members
- [AD43] Android Open Source Project, the debugging page of source.android.com (docs/core/tests/debug), section "Crash
  dumps and tombstones": signal handlers registered when a dynamically linked program starts, which on a crash write a
  basic crash dump to the system's log and a tombstone to `/data/tombstones`; debuggerd before Android 8.0, crash_dump32
  and crash_dump64 from 8.0; read 26 December 2026. https://source.android.com/docs/core/tests/debug
