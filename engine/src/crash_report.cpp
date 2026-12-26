// A report of a program's crash on its error output (crash_report.h).
#include "crash_report.h"

#include <cstddef>
#include <cstdint>
#include <cstring>

// Text without the C library, from static buffers, for the paths that have almost no stack left (a stack overflow on
// Windows) or must not allocate (a signal handler on Linux): a string, and a number as `width` hexadecimal digits.
static char* put_text(char* p, const char* s) {
    while (*s != 0) *p++ = *s++;
    return p;
}

static char* put_hex(char* p, uint64_t v, int width, const char* digits) {
    for (int i = width - 1; i >= 0; --i, v >>= 4) p[i] = digits[v & 15];
    return p + width;
}

// One register as "name value", four to a line, each line beginning with "crash: " (interfaces.md, Section 38).
static char* put_reg(char* p, int* count, const char* name, uint64_t v, const char* digits) {
    p = put_text(p, *count == 0 ? "crash: " : *count % 4 == 0 ? "\ncrash: " : "  ");
    const char* q = p;
    p = put_text(p, name);
    while (p - q < 3) *p++ = ' ';
    *p++ = ' ';
    ++*count;
    return put_hex(p, v, 16, digits);
}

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

#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cwchar>

#pragma comment(lib, "dbghelp.lib")

static const char* const kDigits = "0123456789ABCDEF";

// The filter the report replaced: the C runtime's, which ends an uncaught C++ exception with terminate(). Every exception
// goes on to it after the report, so that the crash ends as it would without the report (interfaces.md, Section 38.1).
static LPTOP_LEVEL_EXCEPTION_FILTER g_previous = nullptr;

// The registers at the crash into a static buffer, ending in a newline. One call per register and no table, so that the
// stack overflow's path, which has almost no stack, can use it too.
static char g_regs[1024];

static const char* format_registers(const CONTEXT* c) {
    char* p = g_regs;
    int n = 0;
#if defined(_M_X64)
    p = put_reg(p, &n, "rax", c->Rax, kDigits);
    p = put_reg(p, &n, "rbx", c->Rbx, kDigits);
    p = put_reg(p, &n, "rcx", c->Rcx, kDigits);
    p = put_reg(p, &n, "rdx", c->Rdx, kDigits);
    p = put_reg(p, &n, "rsi", c->Rsi, kDigits);
    p = put_reg(p, &n, "rdi", c->Rdi, kDigits);
    p = put_reg(p, &n, "rbp", c->Rbp, kDigits);
    p = put_reg(p, &n, "rsp", c->Rsp, kDigits);
    p = put_reg(p, &n, "r8", c->R8, kDigits);
    p = put_reg(p, &n, "r9", c->R9, kDigits);
    p = put_reg(p, &n, "r10", c->R10, kDigits);
    p = put_reg(p, &n, "r11", c->R11, kDigits);
    p = put_reg(p, &n, "r12", c->R12, kDigits);
    p = put_reg(p, &n, "r13", c->R13, kDigits);
    p = put_reg(p, &n, "r14", c->R14, kDigits);
    p = put_reg(p, &n, "r15", c->R15, kDigits);
    p = put_reg(p, &n, "rip", c->Rip, kDigits);
    p = put_reg(p, &n, "efl", c->EFlags, kDigits);
#elif defined(_M_ARM64)
    static const char* const names[] = {"x0",  "x1",  "x2",  "x3",  "x4",  "x5",  "x6",  "x7",  "x8",  "x9",
                                        "x10", "x11", "x12", "x13", "x14", "x15", "x16", "x17", "x18", "x19",
                                        "x20", "x21", "x22", "x23", "x24", "x25", "x26", "x27", "x28"};
    for (int i = 0; i < 29; ++i) p = put_reg(p, &n, names[i], c->X[i], kDigits);
    p = put_reg(p, &n, "fp", c->Fp, kDigits);
    p = put_reg(p, &n, "lr", c->Lr, kDigits);
    p = put_reg(p, &n, "sp", c->Sp, kDigits);
    p = put_reg(p, &n, "pc", c->Pc, kDigits);
    p = put_reg(p, &n, "psr", c->Cpsr, kDigits);
#else
    (void)c;
#endif
    if (n > 0) *p++ = '\n';
    *p = 0;
    return g_regs;
}

static void write_err(const char* s) {
    DWORD written = 0;
    WriteFile(GetStdHandle(STD_ERROR_HANDLE), s, static_cast<DWORD>(std::strlen(s)), &written, nullptr);
}

// The registers and the stack walk from a context, after the report's first lines. Its frame holds a CONTEXT and the
// symbol buffers, several kilobytes, so it never runs on an overflowed stack (crash_report_filter below).
static __declspec(noinline) void crash_report_stack(const CONTEXT* c) {
    std::fputs(format_registers(c), stderr);
    std::fflush(stderr);
    HANDLE proc = GetCurrentProcess(), thread = GetCurrentThread();
    SymSetOptions(SYMOPT_LOAD_LINES | SYMOPT_UNDNAME | SYMOPT_DEFERRED_LOADS);
    SymInitialize(proc, nullptr, TRUE);
    // the program's own folder after DbgHelp's default path (the working folder, _NT_SYMBOL_PATH): the PDB files of
    // the option SCM_DEBUG_FILES (BUILDING.md) are put beside the programs, which name them without a folder
    char search[4 * MAX_PATH] = {}, self[MAX_PATH] = {};
    if (SymGetSearchPath(proc, search, MAX_PATH) && GetModuleFileNameA(nullptr, self, MAX_PATH) > 0) {
        if (char* slash = std::strrchr(self, '\\')) *slash = 0;
        if (std::strlen(search) + std::strlen(self) + 2 < sizeof(search)) {
            if (search[0] != 0) std::strcat(search, ";");
            std::strcat(search, self);
            SymSetSearchPath(proc, search);
        }
    }
    CONTEXT ctx = *c;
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
}

// The report of an exception: the exception, the address, then the registers and the stack walk.
static void crash_report_write(EXCEPTION_POINTERS* ep) {
    const EXCEPTION_RECORD* er = ep->ExceptionRecord;
    std::fprintf(stderr, "crash: exception 0x%08lX at %p, thread %lu\n", static_cast<unsigned long>(er->ExceptionCode),
                 er->ExceptionAddress, static_cast<unsigned long>(GetCurrentThreadId()));
    if (er->ExceptionCode == EXCEPTION_ACCESS_VIOLATION && er->NumberParameters >= 2)
        std::fprintf(stderr, "crash: %s address %p\n",
                     er->ExceptionInformation[0] == 0 ? "reading" : er->ExceptionInformation[0] == 8 ? "executing" : "writing",
                     reinterpret_cast<void*>(er->ExceptionInformation[1]));
    crash_report_stack(ep->ContextRecord);
}

// A stack overflow leaves the thread a few kilobytes of stack at most, too little for the walk: the exception's line and
// the registers, written from static buffers with WriteFile, without the C library's formatting.
static void crash_report_overflow(EXCEPTION_POINTERS* ep) {
    static char line[96];
    char* p = put_text(line, "crash: exception 0xC00000FD (stack overflow) at ");
    p = put_hex(p, reinterpret_cast<uintptr_t>(ep->ExceptionRecord->ExceptionAddress), 2 * sizeof(void*), kDigits);
    put_text(p, "; no stack walk\n")[0] = 0;
    write_err(line);
    write_err(format_registers(ep->ContextRecord));
}

// The dump (opt-in: the environment variable SCM_CRASH_DUMP names a folder; the user's choice, interfaces.md, Section
// 38): a minidump of every thread's registers and stack and the list of loaded modules, written by a thread that waits
// from the start for a crash, so that a crashed thread, even one whose stack overflowed, needs no stack for it.
static wchar_t g_dump_dir[MAX_PATH];
static wchar_t g_program[MAX_PATH];
static HANDLE g_dump_go = nullptr, g_dump_done = nullptr;
static EXCEPTION_POINTERS* g_dump_ep = nullptr;
static DWORD g_dump_thread_id = 0;

static DWORD WINAPI dump_thread(void*) {
    WaitForSingleObject(g_dump_go, INFINITE);
    SYSTEMTIME t;
    GetLocalTime(&t);
    wchar_t path[MAX_PATH + 160];
    std::swprintf(path, sizeof(path) / sizeof(path[0]), L"%ls\\%ls-%04u%02u%02u-%02u%02u%02u-%lu.dmp", g_dump_dir,
                  g_program, t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond,
                  static_cast<unsigned long>(GetCurrentProcessId()));
    DWORD error = 0;
    HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (f == INVALID_HANDLE_VALUE) {
        error = GetLastError();
    } else {
        MINIDUMP_EXCEPTION_INFORMATION mei = {g_dump_thread_id, g_dump_ep, FALSE};
        const MINIDUMP_TYPE type = static_cast<MINIDUMP_TYPE>(MiniDumpNormal | MiniDumpWithThreadInfo);
        if (!MiniDumpWriteDump(GetCurrentProcess(), GetCurrentProcessId(), f, type, &mei, nullptr, nullptr))
            error = GetLastError();
        CloseHandle(f);
        if (error != 0) DeleteFileW(path);
    }
    static char utf8[3 * (MAX_PATH + 160)];
    if (WideCharToMultiByte(CP_UTF8, 0, path, -1, utf8, sizeof(utf8), nullptr, nullptr) == 0) std::strcpy(utf8, "?");
    static char head[64];
    if (error == 0) {
        std::strcpy(head, "crash: dump written to ");
    } else {
        char* p = put_text(head, "crash: no dump, error 0x");
        put_text(put_hex(p, error, 8, kDigits), ", writing ")[0] = 0;
    }
    write_err(head);
    write_err(utf8);
    write_err("\n");
    SetEvent(g_dump_done);
    return 0;
}

static void dump_install() {
    wchar_t v[MAX_PATH];
    const DWORD n = GetEnvironmentVariableW(L"SCM_CRASH_DUMP", v, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return;  // not set (the default): no dump
    if (GetFullPathNameW(v, MAX_PATH, g_dump_dir, nullptr) == 0) return;
    CreateDirectoryW(g_dump_dir, nullptr);  // the folder itself, if it is new; its parent must exist
    wchar_t self[MAX_PATH];
    const DWORD m = GetModuleFileNameW(nullptr, self, MAX_PATH);
    const wchar_t* name = m > 0 && m < MAX_PATH ? std::wcsrchr(self, L'\\') : nullptr;
    std::wcsncpy(g_program, name != nullptr ? name + 1 : L"program", MAX_PATH - 1);
    if (wchar_t* dot = std::wcsrchr(g_program, L'.')) *dot = 0;
    g_dump_go = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    g_dump_done = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (g_dump_go == nullptr || g_dump_done == nullptr ||
        CreateThread(nullptr, 64 * 1024, dump_thread, nullptr, 0, nullptr) == nullptr)
        g_dump_go = nullptr;
}

// One report per process: a crash inside the report, or an ending that passes through more than one of the handlers
// below (an uncaught exception's filter, then terminate()'s abort()), gives no second one.
static volatile LONG g_entered = 0;

static void dump_if_asked(EXCEPTION_POINTERS* ep) {  // the opt-in dump, by its own thread
    if (g_dump_go == nullptr) return;
    g_dump_ep = ep;
    g_dump_thread_id = GetCurrentThreadId();
    SetEvent(g_dump_go);
    WaitForSingleObject(g_dump_done, 60 * 1000);
}

static LONG WINAPI crash_report_filter(EXCEPTION_POINTERS* ep) {
    if (InterlockedExchange(&g_entered, 1) == 0) {
        if (ep->ExceptionRecord->ExceptionCode == EXCEPTION_STACK_OVERFLOW) crash_report_overflow(ep);
        else crash_report_write(ep);
        dump_if_asked(ep);
    }
    // the C runtime's filter next (terminate() for a C++ exception), then the system's own handling: the exit code stays
    // what it is without the report
    return g_previous != nullptr ? g_previous(ep) : EXCEPTION_CONTINUE_SEARCH;
}

// The endings that the C runtime finishes with its fail-fast, past every exception filter (interfaces.md, Section 38.1,
// fault 4): abort(), with it terminate() and a pure virtual call, which both end in abort(), and a C library call with
// an invalid argument. abort() calls a SIGABRT handler first when one is set, and the invalid-argument handling calls
// the invalid-parameter handler; each reports from the context of the call, with a record of STATUS_FATAL_APP_EXIT for
// the opt-in dump, and the process then ends as without the report (exit code 0xC0000409).
static void report_here(const char* first_line) {
    static CONTEXT ctx;
    RtlCaptureContext(&ctx);
    std::fputs(first_line, stderr);
    crash_report_stack(&ctx);
    static EXCEPTION_RECORD rec;
    rec.ExceptionCode = 0x40000015;  // STATUS_FATAL_APP_EXIT (ntstatus.h), the code abort() reports to the system
    rec.ExceptionFlags = EXCEPTION_NONCONTINUABLE;
#if defined(_M_X64)
    rec.ExceptionAddress = reinterpret_cast<void*>(ctx.Rip);
#elif defined(_M_ARM64)
    rec.ExceptionAddress = reinterpret_cast<void*>(ctx.Pc);
#endif
    static EXCEPTION_POINTERS ep;
    ep.ExceptionRecord = &rec;
    ep.ContextRecord = &ctx;
    dump_if_asked(&ep);
}

static void crash_report_abort(int) {
    if (InterlockedExchange(&g_entered, 1) == 0) {
        char line[96];
        std::snprintf(line, sizeof(line), "crash: abort() (SIGABRT), thread %lu\n",
                      static_cast<unsigned long>(GetCurrentThreadId()));
        report_here(line);
    }
    // returning lets abort() end the process as it would without the handler
}

static void crash_report_invalid(const wchar_t* expression, const wchar_t* function, const wchar_t* file,
                                 unsigned int line_number, uintptr_t) {
    if (InterlockedExchange(&g_entered, 1) == 0) {
        std::fprintf(stderr, "crash: invalid parameter in a C library call, thread %lu\n",
                     static_cast<unsigned long>(GetCurrentThreadId()));
        if (expression != nullptr && function != nullptr && file != nullptr)  // given in debug builds only
            std::fprintf(stderr, "crash: %ls in %ls, %ls line %u\n", expression, function, file, line_number);
        report_here("");
    }
    std::abort();  // the program ends as before, rather than going on with the call's error return
}

void crash_report_install() {
    dump_install();
    g_previous = SetUnhandledExceptionFilter(crash_report_filter);
    std::signal(SIGABRT, crash_report_abort);
    _set_invalid_parameter_handler(crash_report_invalid);
}

#else  // Linux and Android

#include <signal.h>
#include <ucontext.h>
#include <unistd.h>
#if defined(__ANDROID__)
#include <dlfcn.h>
#include <unwind.h>
#else
#include <execinfo.h>
#endif

static const char* const kDigits = "0123456789abcdef";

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
        buf[--n] = kDigits[v % static_cast<uintptr_t>(base)];
        v /= static_cast<uintptr_t>(base);
    } while (v != 0 && n > 0);
    crash_write(buf + n);
}

// The registers at the signal, from the context the kernel saved, into a static buffer ending in a newline.
static char g_regs[1024];

static const char* format_registers(const void* context) {
    char* p = g_regs;
    int n = 0;
    const ucontext_t* uc = static_cast<const ucontext_t*>(context);
#if defined(__x86_64__)
    const greg_t* g = uc->uc_mcontext.gregs;
    const struct {
        const char* name;
        int i;
    } r[] = {{"rax", REG_RAX}, {"rbx", REG_RBX}, {"rcx", REG_RCX}, {"rdx", REG_RDX}, {"rsi", REG_RSI}, {"rdi", REG_RDI},
             {"rbp", REG_RBP}, {"rsp", REG_RSP}, {"r8", REG_R8},   {"r9", REG_R9},   {"r10", REG_R10}, {"r11", REG_R11},
             {"r12", REG_R12}, {"r13", REG_R13}, {"r14", REG_R14}, {"r15", REG_R15}, {"rip", REG_RIP}, {"efl", REG_EFL}};
    for (const auto& x : r) p = put_reg(p, &n, x.name, static_cast<uint64_t>(g[x.i]), kDigits);
#elif defined(__aarch64__)
    static const char* const names[] = {"x0",  "x1",  "x2",  "x3",  "x4",  "x5",  "x6",  "x7",  "x8",  "x9",
                                        "x10", "x11", "x12", "x13", "x14", "x15", "x16", "x17", "x18", "x19",
                                        "x20", "x21", "x22", "x23", "x24", "x25", "x26", "x27", "x28", "fp",
                                        "lr"};
    for (int i = 0; i < 31; ++i) p = put_reg(p, &n, names[i], uc->uc_mcontext.regs[i], kDigits);
    p = put_reg(p, &n, "sp", uc->uc_mcontext.sp, kDigits);
    p = put_reg(p, &n, "pc", uc->uc_mcontext.pc, kDigits);
    p = put_reg(p, &n, "psr", uc->uc_mcontext.pstate, kDigits);
#else
    (void)uc;
#endif
    if (n > 0) *p++ = '\n';
    *p = 0;
    return g_regs;
}

#if defined(__ANDROID__)
// Android has backtrace() only from API 33 and the app runs from API 28 (framework_plan.md, Section 159.10), so the
// NDK's unwinder walks the stack on every version, and dladdr names each frame's module and the nearest exported
// function, written as backtrace_symbols_fd writes them: module(function+offset) [address], or module(+offset)
// [address] from the module's start where no function is exported there. dladdr allocates nothing, but takes the
// dynamic linker's lock: a crash inside the linker itself would stop the report there (best effort, crash_report.h).
struct UnwindWalk {
    void** frames;
    int n;
    int max;
};

static _Unwind_Reason_Code unwind_frame(struct _Unwind_Context* ctx, void* arg) {
    UnwindWalk* w = static_cast<UnwindWalk*>(arg);
    const uintptr_t pc = _Unwind_GetIP(ctx);
    if (pc == 0) return _URC_NO_REASON;
    if (w->n >= w->max) return _URC_END_OF_STACK;
    w->frames[w->n++] = reinterpret_cast<void*>(pc);
    return _URC_NO_REASON;
}

static int stack_frames(void** frames, int max) {
    UnwindWalk w{frames, 0, max};
    _Unwind_Backtrace(unwind_frame, &w);
    return w.n;
}

static void write_frames(void* const* frames, int n) {
    for (int i = 0; i < n; ++i) {
        const uintptr_t pc = reinterpret_cast<uintptr_t>(frames[i]);
        Dl_info dl = {};
        if (dladdr(frames[i], &dl) != 0 && dl.dli_fname != nullptr) {
            crash_write(dl.dli_fname);
            crash_write("(");
            if (dl.dli_sname != nullptr && dl.dli_saddr != nullptr) {
                crash_write(dl.dli_sname);
                crash_write("+0x");
                crash_write_number(pc - reinterpret_cast<uintptr_t>(dl.dli_saddr), 16);
            } else {
                crash_write("+0x");
                crash_write_number(pc - reinterpret_cast<uintptr_t>(dl.dli_fbase), 16);
            }
            crash_write(") ");
        }
        crash_write("[0x");
        crash_write_number(pc, 16);
        crash_write("]\n");
    }
}

// Android's own crash handlers, which every dynamically linked program registers as it starts, write a crash dump to the
// system's log and a tombstone with every thread's stack to /data/tombstones (source.android.com, docs/core/tests/debug,
// "Crash dumps and tombstones"). The report keeps the handlers it replaces and passes each crash on to them.
static const int kCrashSignals[] = {SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGABRT};
static struct sigaction g_previous[sizeof(kCrashSignals) / sizeof(kCrashSignals[0])];
#endif

static void crash_report_signal(int sig, siginfo_t* info, void* context) {
    crash_write("crash: signal ");
    crash_write_number(static_cast<uintptr_t>(sig), 10);
    const char* what = sig == SIGSEGV ? " (SIGSEGV)" : sig == SIGBUS ? " (SIGBUS)" : sig == SIGFPE ? " (SIGFPE)"
                     : sig == SIGILL ? " (SIGILL)" : sig == SIGABRT ? " (SIGABRT)" : "";
    crash_write(what);
    crash_write(", address 0x");
    crash_write_number(reinterpret_cast<uintptr_t>(info ? info->si_addr : nullptr), 16);
    crash_write("\n");
    if (context != nullptr) crash_write(format_registers(context));
    void* frames[64];
#if defined(__ANDROID__)
    write_frames(frames, stack_frames(frames, 64));
    // The handler this one replaced gets the crash next, with the fault's own address: a fault raised by an
    // instruction (si_code > 0) recurs when the handler returns, and a signal a process sent (abort()) is sent again.
    for (size_t i = 0; i < sizeof(kCrashSignals) / sizeof(kCrashSignals[0]); ++i)
        if (kCrashSignals[i] == sig) sigaction(sig, &g_previous[i], nullptr);
    if (info == nullptr || info->si_code <= 0) raise(sig);
#else
    const int n = backtrace(frames, 64);
    backtrace_symbols_fd(frames, n, 2);  // module(function+offset) [address], one per line
    signal(sig, SIG_DFL);                // SA_RESETHAND did so already; the crash goes on as before
    raise(sig);
#endif
}

void crash_report_install() {
    void* first[1];
#if defined(__ANDROID__)
    stack_frames(first, 1);  // finds the unwinding tables now rather than inside a crash
#else
    backtrace(first, 1);  // loads the unwinder now, since its first use allocates
#endif
    static char alt[64 * 1024];  // a stack of its own, so that a stack overflow is reported too (this thread's)
    stack_t ss = {};
    ss.ss_sp = alt;
    ss.ss_size = sizeof(alt);
    sigaltstack(&ss, nullptr);
    struct sigaction sa = {};
    sa.sa_sigaction = crash_report_signal;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_SIGINFO | SA_RESETHAND | SA_ONSTACK;
#if defined(__ANDROID__)
    for (size_t i = 0; i < sizeof(kCrashSignals) / sizeof(kCrashSignals[0]); ++i)
        sigaction(kCrashSignals[i], &sa, &g_previous[i]);
#else
    const int signals[] = {SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGABRT};
    for (int s : signals) sigaction(s, &sa, nullptr);
#endif
}

#endif
