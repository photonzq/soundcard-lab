// Check of the crash report (engine/src/crash_report.h; interfaces.md, Section 38): the program runs copies of itself
// that install the report and then crash on purpose, and reads each copy's error output and its ending. A null pointer
// written: the exception (Windows) or the signal (Linux), the faulting address, frames naming this program's module,
// the exit code or signal the crash's own. A stack overflow: on Windows one line and the exit code 0xC00000FD, on Linux a
// report from the handler's own stack. An uncaught C++ exception: a report, and on Windows the C runtime's ending
// (terminate(), 0xC0000409) as without the report. abort() and a C library call with an invalid argument: a report, on
// Windows from the SIGABRT and the invalid-parameter handlers, one report each, and the exit code 0xC0000409 as without
// the report (interfaces.md, Section 38.1, fault 4). The registers in every report, the instruction pointer where the
// crash is. The opt-in dump: on Windows with SCM_CRASH_DUMP naming a folder a minidump there, named in the report, and
// none without it; on Linux the variable does nothing. And rec_log_reason (record_files.h), which picks the line of a
// recorder's log that the gateway names: the report's first line. No engine is needed.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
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

// The number after `key` in the text, read as hexadecimal (the 16 digits of a register, or an address), 0 if absent.
static unsigned long long hex_after(const std::string& s, const std::string& key) {
    const size_t at = s.find(key);
    return at == std::string::npos ? 0 : std::strtoull(s.c_str() + at + key.size(), nullptr, 16);
}

// A minidump read back (the layout of minidumpapiset.h): the exception stream's code (stream 6; 0 when absent), and
// whether the thread list (3) and the module list (4) are there.
struct DumpRead {
    unsigned code = 0;
    bool threads = false, modules = false;
};

static DumpRead read_dump(const std::filesystem::path& path) {
    DumpRead d;
    std::ifstream in(path, std::ios::binary);
    std::string b((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    auto u32 = [&b](size_t at) {
        uint32_t v = 0;
        if (at + 4 <= b.size()) std::memcpy(&v, b.data() + at, 4);
        return v;
    };
    if (b.size() < 32 || b.compare(0, 4, "MDMP") != 0) return d;
    const uint32_t streams = u32(8), dir = u32(12);
    for (uint32_t i = 0; i < streams; ++i) {
        const uint32_t type = u32(dir + 12 * i), rva = u32(dir + 12 * i + 8);
        if (type == 6) d.code = u32(rva + 8);  // ThreadId, alignment, then the EXCEPTION record's code
        if (type == 3) d.threads = u32(rva) > 0;
        if (type == 4) d.modules = u32(rva) > 0;
    }
    return d;
}

// Whether a copy's output holds the report's dump line, written or not (the shell's "(core dumped)" is not one).
static bool dump_line(const std::string& out) { return has(out, "crash: dump ") || has(out, "crash: no dump"); }

static void set_dump_folder(const std::string& dir) {  // "" takes the variable away
#ifdef _WIN32
    _putenv_s("SCM_CRASH_DUMP", dir.c_str());
#else
    if (dir.empty()) unsetenv("SCM_CRASH_DUMP");
    else setenv("SCM_CRASH_DUMP", dir.c_str(), 1);
#endif
}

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
        } else if (mode == "abort") {
            std::abort();
        } else if (mode == "invalid") {
            std::FILE* volatile f = nullptr;  // a C library call with an invalid argument
            std::fclose(f);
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
    const Run aborted = run_copy(argv[0], "abort");
    const Run invalid = run_copy(argv[0], "invalid");
    namespace fs = std::filesystem;
    const fs::path dumps = fs::temp_directory_path() / ("scm-crash-dump-check-" + std::to_string(std::rand()));
    std::error_code ec;
    fs::remove_all(dumps, ec);
    set_dump_folder(dumps.string());
    const Run crash_dumped = run_copy(argv[0], "crash");
    const Run overflow_dumped = run_copy(argv[0], "overflow");
    set_dump_folder("");
    const Run crash_plain = run_copy(argv[0], "crash");
    int dump_files = 0;
    bool dumps_valid = true, codes_null = false, codes_overflow = false, lists = true;
    uintmax_t largest = 0;
    for (fs::directory_iterator it(dumps, ec), end; !ec && it != end; it.increment(ec)) {
        if (it->path().extension() != ".dmp") continue;
        ++dump_files;
        std::ifstream in(it->path(), std::ios::binary);
        char sig[4] = {};
        in.read(sig, 4);
        dumps_valid = dumps_valid && std::memcmp(sig, "MDMP", 4) == 0;
        largest = std::max<uintmax_t>(largest, fs::file_size(it->path(), ec));
        const DumpRead d = read_dump(it->path());
        codes_null = codes_null || d.code == 0xC0000005u;
        codes_overflow = codes_overflow || d.code == 0xC00000FDu;
        lists = lists && d.threads && d.modules;
    }
    fs::remove_all(dumps, ec);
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
    check("uncaught exception: one report, none again from terminate()'s abort()", !has(thrown.out, "crash: abort()"),
          "");
    // abort() and an invalid argument, which the C runtime ends with its fail-fast past the filter (interfaces.md,
    // Section 38.1, fault 4): reported by the SIGABRT and the invalid-parameter handlers, the exit code as without them
    check("abort(): reported (SIGABRT handler)", has(aborted.out, "crash: abort() (SIGABRT), thread "), "");
    check("abort(): the registers and frames naming this program's module",
          has(aborted.out, "crash: rip ") && has(aborted.out, " " + module + "+0x"), module);
    std::snprintf(code, sizeof(code), "0x%X", static_cast<unsigned>(aborted.status));
    check("abort(): the exit code as without the report (0xC0000409)",
          static_cast<unsigned>(aborted.status) == 0xC0000409u, code);
    check("invalid argument: reported (invalid-parameter handler)",
          has(invalid.out, "crash: invalid parameter in a C library call, thread "), "");
    check("invalid argument: one report, none again from the abort() that follows", !has(invalid.out, "crash: abort()"),
          "");
    std::snprintf(code, sizeof(code), "0x%X", static_cast<unsigned>(invalid.status));
    check("invalid argument: the exit code as without the report (0xC0000409)",
          static_cast<unsigned>(invalid.status) == 0xC0000409u, code);
    // the registers: four to a line, the instruction pointer where the crash is
    char seen[96];
    std::snprintf(seen, sizeof(seen), "rip %016llX, crash at %016llX", hex_after(crash.out, "rip "),
                  hex_after(crash.out, "crash: exception 0xC0000005 at "));
    check("registers: given, rax to r15, rip and the flags", has(crash.out, "crash: rax ") && has(crash.out, "  r15 ") &&
          has(crash.out, "crash: rip ") && has(crash.out, "  efl "), "");
    check("registers: rip is the crash's address", hex_after(crash.out, "rip ") != 0 &&
          hex_after(crash.out, "rip ") == hex_after(crash.out, "crash: exception 0xC0000005 at "), seen);
    std::snprintf(seen, sizeof(seen), "rip %016llX, rsp %016llX", hex_after(overflow.out, "rip "),
                  hex_after(overflow.out, "rsp "));
    check("registers: also after a stack overflow, rip its address", hex_after(overflow.out, "rip ") != 0 &&
          hex_after(overflow.out, "rip ") == hex_after(overflow.out, "(stack overflow) at "), seen);
    // the dump, opt-in
    check("dump: none without SCM_CRASH_DUMP (the default)", !dump_line(crash.out) && !dump_line(crash_plain.out), "");
    check("dump: with it, a null write's dump named in the report", has(crash_dumped.out, "crash: dump written to "), "");
    check("dump: and a stack overflow's, by the dump's own thread", has(overflow_dumped.out, "crash: dump written to "),
          "");
    std::snprintf(seen, sizeof(seen), "%d files, the largest %.2f MB", dump_files, static_cast<double>(largest) / 1e6);
    check("dump: two minidump files (MDMP), of stacks and registers only (under 50 MB)",
          dump_files == 2 && dumps_valid && largest > 0 && largest < 50000000, seen);
    check("dump: read back, one holds the null write (0xC0000005) and one the stack overflow (0xC00000FD), each with "
          "its threads and modules", codes_null && codes_overflow && lists, "");
    std::snprintf(code, sizeof(code), "0x%X, 0x%X", static_cast<unsigned>(crash_dumped.status),
                  static_cast<unsigned>(overflow_dumped.status));
    check("dump: the exit codes as without it (0xC0000005, 0xC00000FD)",
          static_cast<unsigned>(crash_dumped.status) == 0xC0000005u &&
              static_cast<unsigned>(overflow_dumped.status) == 0xC00000FDu, code);
#else
    check("null write: the signal named, 11 (SIGSEGV)", has(crash.out, "crash: signal 11 (SIGSEGV)"), "");
    check("null write: the faulting address 0x0", has(crash.out, ", address 0x0\n"), "");
    check("null write: frames naming this program", has(crash.out, module), module);
    check("null write: the copy ended by its signal", WIFSIGNALED(crash.status) || (WIFEXITED(crash.status) &&
          WEXITSTATUS(crash.status) != 0), "");
    check("stack overflow: reported from the handler's own stack (SIGSEGV)", has(overflow.out, "crash: signal 11 (SIGSEGV)"),
          "");
    check("uncaught exception: reported (SIGABRT after terminate())", has(thrown.out, "crash: signal 6 (SIGABRT)"), "");
    check("abort(): reported (SIGABRT)", has(aborted.out, "crash: signal 6 (SIGABRT)"), "");
    check("abort(): the copy ended by its signal", WIFSIGNALED(aborted.status) || (WIFEXITED(aborted.status) &&
          WEXITSTATUS(aborted.status) != 0), "");
    check("invalid argument: reported (the C library faults, SIGSEGV)", has(invalid.out, "crash: signal 11 (SIGSEGV)"),
          "");
    // the registers: rip is the faulting frame's address, which backtrace_symbols_fd gives in brackets
    char want[48];
    std::snprintf(want, sizeof(want), "[0x%llx]", hex_after(crash.out, "rip "));
    check("registers: given, rax to r15, rip and the flags", has(crash.out, "crash: rax ") && has(crash.out, "  r15 ") &&
          has(crash.out, "crash: rip ") && has(crash.out, "  efl "), "");
    check("registers: rip is the faulting frame's address", hex_after(crash.out, "rip ") != 0 && has(crash.out, want), want);
    check("dump: SCM_CRASH_DUMP does nothing on Linux (no dump line, no file)",
          !dump_line(crash_dumped.out) && dump_files == 0, "");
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
