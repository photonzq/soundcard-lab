// Check of the crash report (engine/src/crash_report.h): the program runs a copy of itself that installs the report and
// then writes through a null pointer, and reads that copy's error output: the exception (Windows) or the signal (Linux),
// the faulting address, and frames naming this program's module. The copy's crash goes on as before, so its exit
// code (Windows) or its signal (Linux) is the crash's own. No engine is needed.
#include <cstdio>
#include <cstdlib>
#include <string>

#include "crash_report.h"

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

int main(int argc, char** argv) {
    if (argc > 1 && std::string(argv[1]) == "crash") {
#ifdef _WIN32
        SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);  // no dialog for this deliberate crash
#endif
        crash_report_install();
        volatile int* p = nullptr;
        *p = 1;  // the deliberate crash
        return 0;
    }
    std::printf("the crash report: a copy of this program crashes on purpose\n");
    const std::string cmd = "\"" + std::string(argv[0]) + "\" crash 2>&1";
    FILE* f = popen(cmd.c_str(), "r");
    std::string out;
    if (f != nullptr) {
        char buf[512];
        while (std::fgets(buf, sizeof(buf), f) != nullptr) out += buf;
    }
    const int status = f != nullptr ? pclose(f) : -1;
    std::printf("---- the copy's error output\n%s----\n", out.c_str());
    std::string module = argv[0];
    const size_t slash = module.find_last_of("/\\");
    if (slash != std::string::npos) module = module.substr(slash + 1);
#ifdef _WIN32
    if (module.size() < 4 || module.substr(module.size() - 4) != ".exe") module += ".exe";
    check("the exception named: access violation, 0xC0000005", out.find("crash: exception 0xC0000005") != std::string::npos,
          "");
    check("the faulting address: writing address 0", out.find("crash: writing address 0000000000000000") != std::string::npos,
          "");
    check("frames naming this program's module and an offset", out.find("  #0  " + module + "+0x") != std::string::npos,
          module);
    char code[32];
    std::snprintf(code, sizeof(code), "0x%X", static_cast<unsigned>(status));
    check("the copy's exit code is the exception's", static_cast<unsigned>(status) == 0xC0000005u, code);
#else
    check("the signal named: 11 (SIGSEGV)", out.find("crash: signal 11 (SIGSEGV)") != std::string::npos, "");
    check("the faulting address: 0x0", out.find(", address 0x0\n") != std::string::npos, "");
    check("frames naming this program", out.find(module) != std::string::npos, module);
    check("the copy ended by its signal", WIFSIGNALED(status) || (WIFEXITED(status) && WEXITSTATUS(status) != 0), "");
#endif
    std::printf("%d failed\n", failures);
    return failures != 0;
}
