// A report of a program's crash on its error output, for the engine, the gateway and the recorder (the user's choice;
// notes/framework/recording.md, Section 7.10; notes/framework/interfaces.md, Section 38). It names the exception or the
// signal and the faulting address, gives the registers at the crash, and then the faulting stack, each frame as its
// module and its offset in the module, and its function and line where symbols can be had (a program built without
// debug information has none of its own, so release builds give module and offset: from those and the same build, a
// map file or a debugger finds the function; on Windows the PDB files of the option SCM_DEBUG_FILES, put beside the
// programs, let the report name it, and on Linux addr2line finds it in their debug files). It runs inside a process
// that has already failed, so it is best effort:
// on Windows it walks the stack with DbgHelp, which may allocate; on Linux it uses only calls that do not, the stack from
// backtrace() written by backtrace_symbols_fd(). A stack overflow on Windows gets its line and the registers without the
// walk, since the overflowed thread has no stack left for it. Afterwards the crash goes on as before: on Windows the
// filter the report replaced (the C runtime's) takes the exception next, so the exit code stays the crash's own
// (0xC0000409 for an uncaught C++ exception, which the C runtime ends with terminate()); on Linux the signal's default
// action ends the program. On Android the NDK's unwinder walks the stack, since backtrace() comes only with API 33,
// and the crash then goes to the handler the report replaced, Android's own, which writes the crash dump to the
// system's log and the tombstone.
//
// A dump is opt-in (the user's choice): on Windows, with the environment variable SCM_CRASH_DUMP naming a folder when the
// program starts, a minidump of every thread's registers and stack and the loaded modules is written there,
// PROGRAM-YYYYMMDD-HHMMSS-PID.dmp, by a thread that waits for the crash from the start, and the report names the file.
// Without the variable nothing waits and nothing is written. On Linux the variable does nothing: the system's own core
// file (the core-size limit, `ulimit -c`) serves instead.
//
// Call crash_report_install() once, early in main.
#pragma once

// On Windows the C runtime ends abort(), terminate(), a pure virtual call and a C library call with an invalid argument
// with its fail-fast, which passes no exception filter; a SIGABRT handler and an invalid-parameter handler report those
// (interfaces.md, Section 38.1, fault 4). Heap corruption and the stack cookie's check stay without a report.
//
// Install the report: on Windows an unhandled-exception filter, a SIGABRT handler and an invalid-parameter handler (and
// the dump's thread when SCM_CRASH_DUMP is set), on Linux handlers of SIGSEGV, SIGBUS, SIGFPE, SIGILL and SIGABRT on a
// stack of their own (crash_report.cpp).
void crash_report_install();
