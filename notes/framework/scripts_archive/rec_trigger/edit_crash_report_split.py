"""The crash report (the user's choice, recording.md Section 7.10) as first written into engine/src/crash_report.h,
split into the header (one declaration) and crash_report.cpp (Windows: an unhandled-exception filter walking the stack
with DbgHelp; Linux: signal handlers with backtrace), so that windows.h stays out of the programs' main files; the
source built into the engine's platform library and the gateway's shared engine sources (CMakeLists.txt); and the
Linux handlers' signals in an array rather than a braced list (which would need <initializer_list>). Argument: the
repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
h = root / "engine/src/crash_report.h"
s = h.read_text(encoding="utf-8")
head, body = s.split("#pragma once\n", 1)
header = (head + "#pragma once\n\n// Install the report: on Windows an unhandled-exception filter, on Linux handlers of "
          "SIGSEGV, SIGBUS, SIGFPE, SIGILL\n// and SIGABRT on a stack of their own (crash_report.cpp).\n"
          "void crash_report_install();\n")
cpp = "// A report of a program's crash on its error output (crash_report.h).\n#include \"crash_report.h\"\n" + body
for a, b in [("inline LONG WINAPI crash_report_filter", "static LONG WINAPI crash_report_filter"),
             ("inline void crash_report_install()", "void crash_report_install()"),
             ("inline void crash_write(", "static void crash_write("),
             ("inline void crash_write_number(", "static void crash_write_number("),
             ("inline void crash_report_signal(", "static void crash_report_signal("),
             ("    for (int s : {SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGABRT}) sigaction(s, &sa, nullptr);",
              "    const int signals[] = {SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGABRT};\n    for (int s : signals) sigaction(s, &sa, nullptr);")]:
    cpp = cpp.replace(a, b)
h.write_text(header, encoding="utf-8", newline="\n")
(root / "engine/src/crash_report.cpp").write_text(cpp, encoding="utf-8", newline="\n")


def edit(rel, pairs):
    p = root / rel
    t = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert t.count(a) == 1, (rel, a[:60])
        t = t.replace(a, b)
    p.write_text(t, encoding="utf-8", newline="\n")


edit("engine/CMakeLists.txt", [
    ("add_library(engine_platform STATIC src/platform_win.cpp src/shm_win.cpp src/engine_host.cpp src/engine_dir.cpp)\n"
     "    target_link_libraries(engine_platform PUBLIC engine_core ole32)",
     "add_library(engine_platform STATIC src/platform_win.cpp src/shm_win.cpp src/engine_host.cpp src/engine_dir.cpp\n"
     "                src/crash_report.cpp)\n    target_link_libraries(engine_platform PUBLIC engine_core ole32 dbghelp)"),
    ("add_library(engine_platform STATIC src/platform_posix.cpp src/shm_posix.cpp src/engine_host.cpp src/engine_dir.cpp)",
     "add_library(engine_platform STATIC src/platform_posix.cpp src/shm_posix.cpp src/engine_host.cpp src/engine_dir.cpp\n"
     "                src/crash_report.cpp)"),
])
edit("gateway/CMakeLists.txt", [
    ('set(ENGINE_SHARED "${ENGINE_SRC}/fft.cpp")',
     '# the crash report (crash_report.h): the engine\'s, for the gateway and the recorder\n'
     'set(ENGINE_SHARED "${ENGINE_SRC}/fft.cpp" "${ENGINE_SRC}/crash_report.cpp")'),
])
print("ok")
