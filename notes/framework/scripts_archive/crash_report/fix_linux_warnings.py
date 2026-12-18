"""The Linux build's warnings in this work: record.cpp's Job aggregate names every field (mode and log were left to
their defaults: -Wmissing-field-initializers), and crash_report_check.cpp's exit-code text is declared in the Windows
branch only and its recursion fills its buffer before reading it (-Wunused-variable, -Wuninitialized). Argument: the
repository root."""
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


edit("gateway/src/record.cpp", [
    ("""    Job job{name, cfg.dir, cfg.format, gw_origin()};
    job.mode = mode;
    job.log = log_name(job);""",
     """    Job job{name, cfg.dir, cfg.format, gw_origin(), mode, ""};
    job.log = log_name(job);"""),
])
edit("gateway/checks/crash_report_check.cpp", [
    ("""    char pad[512];
    pad[n % 512] = static_cast<char>(n);""",
     """    char pad[512];
    std::memset(pad, n & 0x7F, sizeof(pad));
    pad[n % 512] = static_cast<char>(n);"""),
    ("""#include <cstdlib>
#include <stdexcept>""", """#include <cstdlib>
#include <cstring>
#include <stdexcept>"""),
    ("""    const Run thrown = run_copy(argv[0], "throw");
    char code[64];
#ifdef _WIN32
""", """    const Run thrown = run_copy(argv[0], "throw");
#ifdef _WIN32
    char code[64];
"""),
])
print("ok")
