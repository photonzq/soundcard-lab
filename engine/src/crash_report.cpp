// A report of a program's crash on its error output (crash_report.h).
#include "crash_report.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
// dbghelp.h needs windows.h first
#include <dbghelp.h>

#include <cstdio>
#include <cstring>

#pragma comment(lib, "dbghelp.lib")

static LONG WINAPI crash_report_filter(EXCEPTION_POINTERS* ep) {
    static volatile LONG entered = 0;
    if (InterlockedExchange(&entered, 1) != 0) return EXCEPTION_CONTINUE_SEARCH;  // a crash in the report: none
    const EXCEPTION_RECORD* er = ep->ExceptionRecord;
    std::fprintf(stderr, "crash: exception 0x%08lX at %p, thread %lu\n", static_cast<unsigned long>(er->ExceptionCode),
                 er->ExceptionAddress, static_cast<unsigned long>(GetCurrentThreadId()));
    if (er->ExceptionCode == EXCEPTION_ACCESS_VIOLATION && er->NumberParameters >= 2)
        std::fprintf(stderr, "crash: %s address %p\n",
                     er->ExceptionInformation[0] == 0 ? "reading" : er->ExceptionInformation[0] == 8 ? "executing" : "writing",
                     reinterpret_cast<void*>(er->ExceptionInformation[1]));
    std::fflush(stderr);
    HANDLE proc = GetCurrentProcess(), thread = GetCurrentThread();
    SymSetOptions(SYMOPT_LOAD_LINES | SYMOPT_UNDNAME | SYMOPT_DEFERRED_LOADS);
    SymInitialize(proc, nullptr, TRUE);
    CONTEXT ctx = *ep->ContextRecord;
    STACKFRAME64 f = {};
#if defined(_M_X64)
    const DWORD machine = IMAGE_FILE_MACHINE_AMD64;
    f.AddrPC.Offset = ctx.Rip;
    f.AddrFrame.Offset = ctx.Rbp;
    f.AddrStack.Offset = ctx.Rsp;
#elif defined(_M_ARM64)
    const DWORD machine = IMAGE_FILE_MACHINE_ARM64;
    f.AddrPC.Offset = ctx.Pc;
    f.AddrFrame.Offset = ctx.Fp;
    f.AddrStack.Offset = ctx.Sp;
#else
    const DWORD machine = IMAGE_FILE_MACHINE_I386;
    f.AddrPC.Offset = ctx.Eip;
    f.AddrFrame.Offset = ctx.Ebp;
    f.AddrStack.Offset = ctx.Esp;
#endif
    f.AddrPC.Mode = f.AddrFrame.Mode = f.AddrStack.Mode = AddrModeFlat;
    for (int i = 0; i < 48 && StackWalk64(machine, proc, thread, &f, &ctx, nullptr, SymFunctionTableAccess64,
                                          SymGetModuleBase64, nullptr) && f.AddrPC.Offset != 0; ++i) {
        const DWORD64 pc = f.AddrPC.Offset, base = SymGetModuleBase64(proc, pc);
        char module[MAX_PATH] = "?";
        if (base != 0 && GetModuleFileNameA(reinterpret_cast<HMODULE>(base), module, MAX_PATH) == 0)
            std::strcpy(module, "?");
        const char* name = std::strrchr(module, '\\');
        name = name ? name + 1 : module;
        alignas(SYMBOL_INFO) char buf[sizeof(SYMBOL_INFO) + 256] = {};
        SYMBOL_INFO* sym = reinterpret_cast<SYMBOL_INFO*>(buf);
        sym->SizeOfStruct = sizeof(SYMBOL_INFO);
        sym->MaxNameLen = 255;
        DWORD64 disp = 0;
        IMAGEHLP_LINE64 line = {};
        line.SizeOfStruct = sizeof(line);
        DWORD line_disp = 0;
        const bool named = SymFromAddr(proc, pc, &disp, sym) != FALSE;
        const bool lined = SymGetLineFromAddr64(proc, pc, &line_disp, &line) != FALSE;
        std::fprintf(stderr, "  #%-2d %s+0x%llx", i, name, static_cast<unsigned long long>(base ? pc - base : pc));
        if (named) std::fprintf(stderr, " %s+0x%llx", sym->Name, static_cast<unsigned long long>(disp));
        if (lined) std::fprintf(stderr, " %s:%lu", line.FileName, static_cast<unsigned long>(line.LineNumber));
        std::fputc('\n', stderr);
    }
    std::fflush(stderr);
    return EXCEPTION_CONTINUE_SEARCH;  // the system's own handling: the exit code stays the exception's
}

void crash_report_install() { SetUnhandledExceptionFilter(crash_report_filter); }

#else  // Linux

#include <execinfo.h>
#include <signal.h>
#include <unistd.h>

#include <cstdint>
#include <cstring>

// Writing without allocating: text, and a number in decimal or hexadecimal.
static void crash_write(const char* s) {
    ssize_t r = write(2, s, std::strlen(s));
    (void)r;
}
static void crash_write_number(uintptr_t v, int base) {
    char buf[24];
    int n = sizeof(buf);
    buf[--n] = 0;
    do {
        buf[--n] = "0123456789abcdef"[v % static_cast<uintptr_t>(base)];
        v /= static_cast<uintptr_t>(base);
    } while (v != 0 && n > 0);
    crash_write(buf + n);
}

static void crash_report_signal(int sig, siginfo_t* info, void*) {
    crash_write("crash: signal ");
    crash_write_number(static_cast<uintptr_t>(sig), 10);
    const char* what = sig == SIGSEGV ? " (SIGSEGV)" : sig == SIGBUS ? " (SIGBUS)" : sig == SIGFPE ? " (SIGFPE)"
                     : sig == SIGILL ? " (SIGILL)" : sig == SIGABRT ? " (SIGABRT)" : "";
    crash_write(what);
    crash_write(", address 0x");
    crash_write_number(reinterpret_cast<uintptr_t>(info ? info->si_addr : nullptr), 16);
    crash_write("\n");
    void* frames[64];
    const int n = backtrace(frames, 64);
    backtrace_symbols_fd(frames, n, 2);  // module(function+offset) [address], one per line
    signal(sig, SIG_DFL);                // SA_RESETHAND did so already; the crash goes on as before
    raise(sig);
}

void crash_report_install() {
    void* first[1];
    backtrace(first, 1);  // loads the unwinder now, since its first use allocates
    static char alt[64 * 1024];  // a stack of its own, so that a stack overflow is reported too (this thread's)
    stack_t ss = {};
    ss.ss_sp = alt;
    ss.ss_size = sizeof(alt);
    sigaltstack(&ss, nullptr);
    struct sigaction sa = {};
    sa.sa_sigaction = crash_report_signal;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_SIGINFO | SA_RESETHAND | SA_ONSTACK;
    const int signals[] = {SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGABRT};
    for (int s : signals) sigaction(s, &sa, nullptr);
}

#endif
