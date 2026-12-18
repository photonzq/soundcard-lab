// Check of the crash report (engine/src/crash_report.h; interfaces.md, Section 38): the program runs copies of itself
// that install the report and then crash on purpose, and reads each copy's error output and its ending. A null pointer
// written: the exception (Windows) or the signal (Linux), the faulting address, frames naming this program's module,
// the exit code or signal the crash's own. A stack overflow: on Windows one line and the exit code 0xC00000FD, on Linux a
// report from the handler's own stack. An uncaught C++ exception: a report, and on Windows the C runtime's ending
// (terminate(), 0xC0000409) as without the report. And rec_log_reason (record_files.h), which picks the line of a
// recorder's log that the gateway names: the report's first line. No engine is needed.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>

#include "crash_report.h"
#include "record_files.h"

#ifdef _WIN32
#include <windows.h>
#define popen _popen
#define pclose _pclose
#else
#include <sys/wait.h>
#endif

static int failures = 0;

static void check(const char* what, bool ok, const std::string& seen) {
    std::printf("  %s %s%s%s\n", ok ? "ok  " : "FAIL", what, seen.empty() ? "" : ": ", seen.c_str());
    if (!ok) ++failures;
}

static volatile int sink;
#ifdef _MSC_VER
__declspec(noinline)
#else
__attribute__((noinline))
#endif
static int deep(int n) {  // a recursion that never ends, its frames kept (no tail call)
    char pad[512];
    std::memset(pad, n & 0x7F, sizeof(pad));
    pad[n % 512] = static_cast<char>(n);
    sink = pad[(n * 7) % 512];
    return n > 0 ? deep(n + 1) + pad[3] : 0;
}

struct Run {
    std::string out;
    int status;
};

// A copy of this program in the mode given, its error output and its ending (pclose's status).
static Run run_copy(const char* self, const char* mode) {
    const std::string cmd = "\"" + std::string(self) + "\" " + mode + " 2>&1";
    Run r{"", -1};
    FILE* f = popen(cmd.c_str(), "r");
    if (f != nullptr) {
        char buf[512];
        while (std::fgets(buf, sizeof(buf), f) != nullptr) r.out += buf;
        r.status = pclose(f);
    }
    std::printf("---- the copy's error output (%s)\n%s----\n", mode, r.out.c_str());
    return r;
}

static bool has(const std::string& s, const std::string& part) { return s.find(part) != std::string::npos; }

int main(int argc, char** argv) {
    if (argc > 1) {
#ifdef _WIN32
        SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);  // no dialog for these deliberate crashes
#endif
        crash_report_install();
        const std::string mode = argv[1];
        if (mode == "crash") {
            volatile int* p = reinterpret_cast<volatile int*>(std::getenv("SCM_UNSET_VARIABLE_X"));  // null at run time
            *p = 1;
        } else if (mode == "overflow") {
            sink = deep(1);
        } else if (mode == "throw") {
            throw std::runtime_error("an uncaught exception");
        }
        return 0;
    }
    std::printf("the crash report: copies of this program crash on purpose\n");
    std::string module = argv[0];
    const size_t slash = module.find_last_of("/\\");
    if (slash != std::string::npos) module = module.substr(slash + 1);
    const Run crash = run_copy(argv[0], "crash");
    const Run overflow = run_copy(argv[0], "overflow");
    const Run thrown = run_copy(argv[0], "throw");
#ifdef _WIN32
    char code[64];
    if (module.size() < 4 || module.substr(module.size() - 4) != ".exe") module += ".exe";
    check("null write: the exception named, 0xC0000005", has(crash.out, "crash: exception 0xC0000005"), "");
    check("null write: writing address 0", has(crash.out, "crash: writing address 0000000000000000"), "");
    check("null write: frames naming this program's module and an offset", has(crash.out, "  #0  " + module + "+0x"),
          module);
    std::snprintf(code, sizeof(code), "0x%X", static_cast<unsigned>(crash.status));
    check("null write: the exit code the exception's, 0xC0000005", static_cast<unsigned>(crash.status) == 0xC0000005u, code);
    check("stack overflow: one line, naming it", has(overflow.out, "crash: exception 0xC00000FD (stack overflow) at ") &&
          has(overflow.out, "; no stack walk"), "");
    std::snprintf(code, sizeof(code), "0x%X", static_cast<unsigned>(overflow.status));
    check("stack overflow: the exit code the overflow's, 0xC00000FD (not an access violation in the report)",
          static_cast<unsigned>(overflow.status) == 0xC00000FDu, code);
    check("uncaught exception: reported from the throw (exception 0xE06D7363)", has(thrown.out, "crash: exception 0xE06D7363"),
          "");
    std::snprintf(code, sizeof(code), "0x%X", static_cast<unsigned>(thrown.status));
    check("uncaught exception: the C runtime's ending as without the report (terminate(), 0xC0000409)",
          static_cast<unsigned>(thrown.status) == 0xC0000409u, code);
#else
    check("null write: the signal named, 11 (SIGSEGV)", has(crash.out, "crash: signal 11 (SIGSEGV)"), "");
    check("null write: the faulting address 0x0", has(crash.out, ", address 0x0\n"), "");
    check("null write: frames naming this program", has(crash.out, module), module);
    check("null write: the copy ended by its signal", WIFSIGNALED(crash.status) || (WIFEXITED(crash.status) &&
          WEXITSTATUS(crash.status) != 0), "");
    check("stack overflow: reported from the handler's own stack (SIGSEGV)", has(overflow.out, "crash: signal 11 (SIGSEGV)"),
          "");
    check("uncaught exception: reported (SIGABRT after terminate())", has(thrown.out, "crash: signal 6 (SIGABRT)"), "");
#endif
    // The line the gateway names for a recorder that did not register (record.cpp, log_tail): the report's first line.
    const std::string first = rec_log_reason(crash.out);
    check("rec_log_reason: a crash's log gives the report's first line", first.rfind("crash: ", 0) == 0 &&
          !has(first, "\n"), first);
    check("rec_log_reason: an uncaught exception's log too, not the runtime's lines before it",
          rec_log_reason(thrown.out).rfind("crash: ", 0) == 0, rec_log_reason(thrown.out));
    check("rec_log_reason: without a report, the last line that is not blank",
          rec_log_reason("armed repeatedly: input\n  no engine: gone  \n\n   \n") == "no engine: gone", "");
    check("rec_log_reason: a blank log gives nothing", rec_log_reason(" \n\n") == "", "");
    std::printf("%d failed\n", failures);
    return failures != 0;
}
