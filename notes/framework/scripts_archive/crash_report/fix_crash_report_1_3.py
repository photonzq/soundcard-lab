"""Faults 1 to 3 of interfaces.md Section 38.1, fixed at the user's request: (1) a stack overflow on Windows gets one
fixed line from a small frame and no stack walk, so the filter no longer faults on the exhausted stack and the exit code
stays 0xC00000FD; (2) the report hands every exception on to the filter it replaced (the C runtime's, which ends an
uncaught C++ exception with terminate()), so the exit codes stay what they were; (3) the gateway's reply for a recorder
that ended before registering names the report's first line ("crash: ...") and the log that holds the stack, from
rec_log_reason in record_files.h/.cpp, which crash_report_check also checks. Argument: the repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("engine/src/crash_report.cpp", [
    ("""static LONG WINAPI crash_report_filter(EXCEPTION_POINTERS* ep) {
    static volatile LONG entered = 0;
    if (InterlockedExchange(&entered, 1) != 0) return EXCEPTION_CONTINUE_SEARCH;  // a crash in the report: none
    const EXCEPTION_RECORD* er = ep->ExceptionRecord;""",
     """// The filter the report replaced: the C runtime's, which ends an uncaught C++ exception with terminate(). Every exception
// goes on to it after the report, so that the crash ends as it would without the report (interfaces.md, Section 38.1).
static LPTOP_LEVEL_EXCEPTION_FILTER g_previous = nullptr;

// The report: the exception, the address and the stack walk. Its frame holds a CONTEXT and the symbol buffers, several
// kilobytes, so it never runs on an overflowed stack (crash_report_filter below).
static __declspec(noinline) void crash_report_write(EXCEPTION_POINTERS* ep) {
    const EXCEPTION_RECORD* er = ep->ExceptionRecord;"""),
    ("""        std::fputc('\\n', stderr);
    }
    std::fflush(stderr);
    return EXCEPTION_CONTINUE_SEARCH;  // the system's own handling: the exit code stays the exception's
}

void crash_report_install() { SetUnhandledExceptionFilter(crash_report_filter); }""",
     """        std::fputc('\\n', stderr);
    }
    std::fflush(stderr);
}

// A stack overflow leaves the thread a few kilobytes of stack at most, too little for the walk: one line, written from
// a static buffer with WriteFile, and the faulting address in hexadecimal, without the C library's formatting.
static void crash_report_overflow(const EXCEPTION_RECORD* er) {
    static char line[] = "crash: exception 0xC00000FD (stack overflow) at 0000000000000000; no stack walk\\n";
    const char* digits = "0123456789ABCDEF";
    uintptr_t a = reinterpret_cast<uintptr_t>(er->ExceptionAddress);
    char* end = std::strstr(line, " at ") + 4 + 2 * sizeof(void*);
    for (char* c = end - 1; c >= end - static_cast<ptrdiff_t>(2 * sizeof(void*)); --c, a >>= 4) *c = digits[a & 15];
    DWORD written = 0;
    WriteFile(GetStdHandle(STD_ERROR_HANDLE), line, static_cast<DWORD>(std::strlen(line)), &written, nullptr);
}

static LONG WINAPI crash_report_filter(EXCEPTION_POINTERS* ep) {
    static volatile LONG entered = 0;
    if (InterlockedExchange(&entered, 1) == 0) {  // one report: a crash inside the report gives none
        if (ep->ExceptionRecord->ExceptionCode == EXCEPTION_STACK_OVERFLOW) crash_report_overflow(ep->ExceptionRecord);
        else crash_report_write(ep);
    }
    // the C runtime's filter next (terminate() for a C++ exception), then the system's own handling: the exit code stays
    // what it is without the report
    return g_previous != nullptr ? g_previous(ep) : EXCEPTION_CONTINUE_SEARCH;
}

void crash_report_install() { g_previous = SetUnhandledExceptionFilter(crash_report_filter); }"""),
    ("""#include <cstdio>
#include <cstring>

#pragma comment(lib, "dbghelp.lib")""",
     """#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>

#pragma comment(lib, "dbghelp.lib")"""),
])
edit("engine/src/crash_report.h", [
    ("""// uses only calls that do not, the stack from backtrace() written by backtrace_symbols_fd(). Afterwards the crash goes
// on as before, so the exit code (Windows) or the signal (Linux) stays the crash's own.""",
     """// uses only calls that do not, the stack from backtrace() written by backtrace_symbols_fd(). A stack overflow on Windows
// gets one line without the walk, since the overflowed thread has no stack left for it. Afterwards the crash goes on as
// before: on Windows the filter the report replaced (the C runtime's) takes the exception next, so the exit code stays
// the crash's own (0xC0000409 for an uncaught C++ exception, which the C runtime ends with terminate()); on Linux the
// signal's default action ends the program."""),
])
edit("gateway/src/record_files.h", [
    ("""bool rec_disarm(int64_t pid, std::string* err);""",
     """bool rec_disarm(int64_t pid, std::string* err);
// The line of a recorder's log that says why it ended: the crash report's first line ("crash: ..."; interfaces.md,
// Section 38) when the log holds one, else its last line that is not blank; "" for a blank log.
std::string rec_log_reason(const std::string& log_text);"""),
])
edit("gateway/src/record_files.cpp", [
    ("""bool rec_disarm(int64_t pid, std::string* err) {""",
     """std::string rec_log_reason(const std::string& text) {
    std::string last;
    size_t at = 0;
    while (at < text.size()) {
        size_t nl = text.find('\\n', at);
        if (nl == std::string::npos) nl = text.size();
        std::string ln = text.substr(at, nl - at);
        at = nl + 1;
        const size_t a = ln.find_first_not_of(" \\t\\r"), b = ln.find_last_not_of(" \\t\\r");
        if (a == std::string::npos) continue;
        ln = ln.substr(a, b - a + 1);
        if (ln.rfind("crash: ", 0) == 0) return ln;  // the report's first line names the crash
        last = ln;
    }
    return last;
}

bool rec_disarm(int64_t pid, std::string* err) {"""),
])
edit("gateway/src/record.cpp", [
    ("""std::string log_tail(const Job& job) {
    std::ifstream in(fs_path(path_join(job.folder, job.log)), std::ios::binary | std::ios::ate);
    if (!in) return "";
    const auto end = static_cast<std::streamoff>(in.tellg());
    in.seekg(std::max<std::streamoff>(0, end - 8192));
    std::string line, last;
    while (std::getline(in, line))
        if (!trim(line).empty()) last = trim(line);
    return last;
}""",
     """// Why a recorder that did not register ended: rec_log_reason of its log's last 16 KiB, which hold a crash report whole
// (its first line names the crash; the stack follows it in the log).
std::string log_tail(const Job& job) {
    std::ifstream in(fs_path(path_join(job.folder, job.log)), std::ios::binary | std::ios::ate);
    if (!in) return "";
    const auto end = static_cast<std::streamoff>(in.tellg());
    in.seekg(std::max<std::streamoff>(0, end - 16384));
    std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    return rec_log_reason(text);
}"""),
    ("""            say(job.name + (code == 0 ? " ended: " : " did not record: ") + (why.empty() ? exit_text : why), code != 0);""",
     """            const std::string reason = why.empty() ? std::string(exit_text)
                                       : why.rfind("crash: ", 0) == 0 ? why + "; the stack is in " + job.log : why;
            say(job.name + (code == 0 ? " ended: " : " did not record: ") + reason, code != 0);"""),
])
print("ok")
