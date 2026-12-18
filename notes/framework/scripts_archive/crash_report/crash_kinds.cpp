// Crash kinds against the crash report (engine/src/crash_report.h; interfaces.md, Section 38.1), built as the release
// builds are (no debug information): which ones it reports, and the exit code or signal with and without it. The
// argument names the crash: null, thread, divide, throw, abort, heap, overflow, overflow-thread; with the prefix plain-
// the report is not installed. The faults are kept opaque to the optimiser (GCC removes a provable null write and turns
// 1 / z into a comparison).
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include "crash_report.h"
#ifdef _WIN32
#include <windows.h>
#endif

static volatile int sink;
#ifdef _MSC_VER
__declspec(noinline)
#else
__attribute__((noinline))
#endif
static int deep(int n) { char pad[512]; pad[n % 512] = static_cast<char>(n); sink = pad[(n * 7) % 512]; return n > 0 ? deep(n + 1) + pad[3] : 0; }

#ifdef _MSC_VER
__declspec(noinline)
#else
__attribute__((noinline))
#endif
static void null_write() { volatile int* p = reinterpret_cast<volatile int*>(std::getenv("SCM_UNSET_VARIABLE_X")); *p = 1; }  // null at run time only

int main(int argc, char** argv) {
#ifdef _WIN32
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
#endif
    std::string k = argc > 1 ? argv[1] : "";
    if (k.rfind("plain-", 0) == 0) k = k.substr(6);  // without the report: the program as it was
    else crash_report_install();
    if (k == "null") null_write();
    else if (k == "thread") { std::thread t([] { null_write(); }); t.join(); }
    else if (k == "throw") throw std::runtime_error("an uncaught exception");
    else if (k == "abort") std::abort();
    else if (k == "overflow") sink = deep(1);
    else if (k == "overflow-thread") { std::thread t([] { sink = deep(1); }); t.join(); }
    else if (k == "heap") { char* volatile p = static_cast<char*>(std::malloc(64)); std::free(p); std::memset(p, 0x41, 64); std::free(p); std::free(p); }
    else if (k == "divide") { volatile int z = 0; sink = 100 / z; }  // 1 / z becomes a comparison in GCC
    std::printf("no crash\n");
    return 0;
}
