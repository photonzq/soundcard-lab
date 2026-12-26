// The engine's few operating-system services besides audio and shared memory (framework plan, Section 37.3): the
// prefix of the mappings' names, the process id, the clocks, sleeping, whether a process still runs, the console's
// stop, the set-up of a thread that runs a stream, and UTF-8 for the endpoints' identifiers.
// Windows: platform_win.cpp. Linux: platform_posix.cpp.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

// The prefix of every mapping's name (notes/framework/interfaces.md, Sections 3 and 27.1): "Local\scm" on Windows,
// "/scm-<uid>" on Linux, <uid> the user's numeric id.
const char* plat_name_prefix();

uint32_t plat_pid();

// UTC in units of 100 ns since 1601-01-01, the engine's start time (Windows' FILETIME).
uint64_t plat_utc_100ns();

// The clock of the packets' time stamps in units of 100 ns: the performance counter on Windows, CLOCK_MONOTONIC on
// Linux (interfaces.md, Section 27.2).
uint64_t plat_monotonic_100ns();

// The local time of day, for the console's log lines.
void plat_local_time(unsigned* hour, unsigned* minute, unsigned* second);

// The local time of day of a UTC moment in plat_utc_100ns's units, to the millisecond (truncated), for the console's
// lines that say when a drop happened (engine_main.cpp, events_to_console).
void plat_local_clock(uint64_t utc_100ns, unsigned* hour, unsigned* minute, unsigned* second, unsigned* millisecond);

void plat_sleep_ms(uint32_t ms);
// A wait that keeps to the millisecond: on Windows Sleep rounds up to the system timer's tick, 15.6 ms by default,
// so this waits on a high-resolution waitable timer (Sleep where the system has none); on Linux nanosleep already does.
void plat_sleep_ms_precise(uint32_t ms);

bool plat_process_alive(uint32_t pid);

// The lock of one instance of the program (framework_plan.md, Section 161, case A), which its engine takes at its first
// step and holds until it ends; the system lets it go when the process ends in any way, a crash included. On Linux a
// file in /dev/shm (named as a shared-memory object, with the leading slash) locked with flock, its descriptor
// close-on-exec, holding the holder's process number; on Windows a named mutex, with an event "<name>-<pid>" that marks
// the holder. plat_lock_take takes it, trying a few times within 100 ms since a launcher's test holds it for a moment,
// and keeps it until the process ends: 1 taken, 0 held by another process, -1 failed (err).
int plat_lock_take(const char* name, char* err, size_t errlen);
// Whether another process holds the lock now: taken and let go at once when it is free.
bool plat_lock_held(const char* name);
// Whether process pid has taken the lock, by the mark plat_lock_take leaves (the launcher waits for its engine's).
bool plat_lock_taken_by(const char* name, uint32_t pid);

// The program's start: UTF-8 output on the console, and *stop set to 1 by Ctrl+C or closing the console (Windows) or by
// SIGINT and SIGTERM (Linux, where SIGPIPE is also ignored). Windows also initialises COM for the main thread. Returns
// false with a message if that fails.
bool plat_init(std::atomic<int>* stop, char* err, size_t errlen);
void plat_done();

// A thread that opens, runs or closes a stream: COM (multithreaded) on Windows; on Linux the stop signals are blocked in
// it, so that they reach the main thread and do not interrupt the stream's waits.
void plat_thread_begin();
void plat_thread_end();

// An endpoint's identifier between UTF-8 and the wide strings of the audio layers (UTF-16 on Windows, UTF-32 on Linux).
// Both write a terminated string of at most n units (n > 0). The first returns false, with an empty string, for an
// empty or invalid input and for one that does not fit (a cut identifier would name another endpoint or none); the
// second cuts a string that does not fit at a whole character.
bool plat_utf8_to_wide(const char* s, wchar_t* out, size_t n);
void plat_wide_to_utf8(const wchar_t* w, char* out, size_t n);
