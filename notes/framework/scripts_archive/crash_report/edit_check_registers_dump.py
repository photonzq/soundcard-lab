"""crash_report_check.cpp: the registers in every report (the instruction pointer equal to the crash's address on
Windows, and to the faulting frame's address on Linux), and the opt-in dump (Windows: SCM_CRASH_DUMP names a folder, a
minidump is written there for a null write and for a stack overflow and named in the report, with the exit codes
unchanged; without the variable none; Linux: the variable does nothing). Argument: the folder of the sources."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "gateway/checks/crash_report_check.cpp"
s = p.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b)


rep("""// report from the handler's own stack. An uncaught C++ exception: a report, and on Windows the C runtime's ending
// (terminate(), 0xC0000409) as without the report. And rec_log_reason (record_files.h), which picks the line of a
// recorder's log that the gateway names: the report's first line. No engine is needed.""",
    """// report from the handler's own stack. An uncaught C++ exception: a report, and on Windows the C runtime's ending
// (terminate(), 0xC0000409) as without the report. The registers in every report, the instruction pointer where the
// crash is. The opt-in dump: on Windows with SCM_CRASH_DUMP naming a folder a minidump there, named in the report, and
// none without it; on Linux the variable does nothing. And rec_log_reason (record_files.h), which picks the line of a
// recorder's log that the gateway names: the report's first line. No engine is needed.""")
rep("""#include <cstring>
#include <stdexcept>
#include <string>
""", """#include <cstring>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
""")
rep("""static bool has(const std::string& s, const std::string& part) { return s.find(part) != std::string::npos; }
""", """static bool has(const std::string& s, const std::string& part) { return s.find(part) != std::string::npos; }

// The number after `key` in the text, read as hexadecimal (the 16 digits of a register, or an address), 0 if absent.
static unsigned long long hex_after(const std::string& s, const std::string& key) {
    const size_t at = s.find(key);
    return at == std::string::npos ? 0 : std::strtoull(s.c_str() + at + key.size(), nullptr, 16);
}

static void set_dump_folder(const std::string& dir) {  // "" takes the variable away
#ifdef _WIN32
    _putenv_s("SCM_CRASH_DUMP", dir.c_str());
#else
    if (dir.empty()) unsetenv("SCM_CRASH_DUMP");
    else setenv("SCM_CRASH_DUMP", dir.c_str(), 1);
#endif
}
""")
rep("""    const Run thrown = run_copy(argv[0], "throw");
#ifdef _WIN32
    char code[64];""", """    const Run thrown = run_copy(argv[0], "throw");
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
    bool dumps_valid = true;
    uintmax_t largest = 0;
    for (fs::directory_iterator it(dumps, ec), end; !ec && it != end; it.increment(ec)) {
        if (it->path().extension() != ".dmp") continue;
        ++dump_files;
        std::ifstream in(it->path(), std::ios::binary);
        char sig[4] = {};
        in.read(sig, 4);
        dumps_valid = dumps_valid && std::memcmp(sig, "MDMP", 4) == 0;
        largest = std::max<uintmax_t>(largest, fs::file_size(it->path(), ec));
    }
    fs::remove_all(dumps, ec);
#ifdef _WIN32
    char code[64];""")
rep("""          static_cast<unsigned>(thrown.status) == 0xC0000409u, code);
#else""", """          static_cast<unsigned>(thrown.status) == 0xC0000409u, code);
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
    check("dump: none without SCM_CRASH_DUMP (the default)", !has(crash.out, "dump") && !has(crash_plain.out, "dump"), "");
    check("dump: with it, a null write's dump named in the report", has(crash_dumped.out, "crash: dump written to "), "");
    check("dump: and a stack overflow's, by the dump's own thread", has(overflow_dumped.out, "crash: dump written to "),
          "");
    std::snprintf(seen, sizeof(seen), "%d files, the largest %.2f MB", dump_files, static_cast<double>(largest) / 1e6);
    check("dump: two minidump files (MDMP), of stacks and registers only (under 50 MB)",
          dump_files == 2 && dumps_valid && largest > 0 && largest < 50000000, seen);
    std::snprintf(code, sizeof(code), "0x%X, 0x%X", static_cast<unsigned>(crash_dumped.status),
                  static_cast<unsigned>(overflow_dumped.status));
    check("dump: the exit codes as without it (0xC0000005, 0xC00000FD)",
          static_cast<unsigned>(crash_dumped.status) == 0xC0000005u &&
              static_cast<unsigned>(overflow_dumped.status) == 0xC00000FDu, code);
#else""")
rep("""    check("uncaught exception: reported (SIGABRT after terminate())", has(thrown.out, "crash: signal 6 (SIGABRT)"), "");
#endif""", """    check("uncaught exception: reported (SIGABRT after terminate())", has(thrown.out, "crash: signal 6 (SIGABRT)"), "");
    // the registers: rip is the faulting frame's address, which backtrace_symbols_fd gives in brackets
    char want[48];
    std::snprintf(want, sizeof(want), "[0x%llx]", hex_after(crash.out, "rip "));
    check("registers: given, rax to r15, rip and the flags", has(crash.out, "crash: rax ") && has(crash.out, "  r15 ") &&
          has(crash.out, "crash: rip ") && has(crash.out, "  efl "), "");
    check("registers: rip is the faulting frame's address", hex_after(crash.out, "rip ") != 0 && has(crash.out, want), want);
    check("dump: SCM_CRASH_DUMP does nothing on Linux (no dump line, no file)",
          !has(crash_dumped.out, "dump") && dump_files == 0, "");
#endif""")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
