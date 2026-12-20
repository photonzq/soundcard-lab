// Which ways of ending a program the crash report (engine/src/crash_report.cpp) reports, as it is installed in the
// engine, the gateway and the recorder: one way per run, chosen by the argument. The parent runs it once per way and
// looks for the report's "crash: " line and the exit code (see crash_abort_probe.ps1 and crash_abort_probe.sh).
//   abort      std::abort(), as assert() and the runtime's own fatal paths call it
//   noexcept   an exception thrown out of a noexcept function: the runtime calls std::terminate() at once
//   thread     an exception escaping a std::thread's function: std::terminate() on that thread
//   purecall   a pure virtual function called from a base class's constructor
//   invalid    a C library call with an invalid parameter (Windows: the runtime's invalid-parameter handler)
//   segv       a null write, the case the report's check covers, for comparison
// A second argument "handlers" installs, after the report, a plain SIGABRT handler and (Windows) an invalid-parameter
// handler that each write one line, to show whether such handlers run before the C runtime's fail-fast.
// Build (Windows, x64 Native Tools):  cl /nologo /O2 /EHsc /std:c++17 /I engine\src crash_abort_probe.cpp engine\src\crash_report.cpp
// Build (Linux):  g++ -O2 -std=c++17 -I engine/src crash_abort_probe.cpp engine/src/crash_report.cpp -o crash_abort_probe
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <thread>

#include "crash_report.h"

static void thrower() noexcept(false) { throw std::runtime_error("escaped"); }
static void no_throw() noexcept { thrower(); }

struct Base;
static void call_pure(Base* b);
struct Base {
    Base() { call_pure(this); }
    virtual ~Base() = default;
    virtual void f() = 0;
};
static void call_pure(Base* b) { b->f(); }
struct Derived : Base {
    void f() override {}
};

static void on_abort(int) {
    std::fputs("probe: SIGABRT handler ran\n", stderr);
    std::fflush(stderr);
}
#ifdef _WIN32
static void on_invalid(const wchar_t*, const wchar_t*, const wchar_t*, unsigned, uintptr_t) {
    std::fputs("probe: invalid-parameter handler ran\n", stderr);
    std::fflush(stderr);
    std::abort();
}
#endif

int main(int argc, char** argv) {
    crash_report_install();
    if (argc > 2 && !std::strcmp(argv[2], "handlers")) {
        std::signal(SIGABRT, on_abort);
#ifdef _WIN32
        _set_invalid_parameter_handler(on_invalid);
#endif
    }
    const char* how = argc > 1 ? argv[1] : "abort";
    std::fprintf(stderr, "probe: %s\n", how);
    std::fflush(stderr);
    if (!std::strcmp(how, "abort")) std::abort();
    if (!std::strcmp(how, "noexcept")) no_throw();
    if (!std::strcmp(how, "thread")) {
        std::thread t([] { throw std::runtime_error("escaped a thread"); });
        t.join();
    }
    if (!std::strcmp(how, "purecall")) {
        Derived d;
        (void)d;
    }
    if (!std::strcmp(how, "invalid")) {
        std::FILE* f = nullptr;
        std::fclose(f);  // an invalid parameter
    }
    if (!std::strcmp(how, "segv")) {
        volatile int* p = nullptr;
        *p = 1;
    }
    std::fprintf(stderr, "probe: returned normally\n");
    return 0;
}
