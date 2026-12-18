// A report of a program's crash on its error output, for the engine, the gateway and the recorder (the user's choice;
// notes/framework/recording.md, Section 7.10). It names the exception or the signal and the faulting address, and then
// the faulting stack, each frame as its module and its offset in the module, and its function and line where symbols
// can be had (a program built without debug information has none of its own, so release builds give module and
// offset: from those and the same build, a map file or a debugger finds the function). It runs inside a process that
// has already failed, so it is best effort: on Windows it walks the stack with DbgHelp, which may allocate; on Linux it
// uses only calls that do not, the stack from backtrace() written by backtrace_symbols_fd(). Afterwards the crash goes
// on as before, so the exit code (Windows) or the signal (Linux) stays the crash's own.
//
// Call crash_report_install() once, early in main.
#pragma once

// Install the report: on Windows an unhandled-exception filter, on Linux handlers of SIGSEGV, SIGBUS, SIGFPE, SIGILL
// and SIGABRT on a stack of their own (crash_report.cpp).
void crash_report_install();
