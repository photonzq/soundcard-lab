"""The rule that a stalled render or capture thread is reported on the engine's console (the stall itself may be the
bigger problem), applied to the FRA's two waits on those threads: await_output (the render thread takes the
excitation's start) and read_window (a stream reaches the frames a step needs). Each prints a line when its time runs
out, before the run fails as before. Held back while another session was editing fra_run.cpp, applied once that work was
committed.
Usage: python fix_stall_logs_fra.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "engine/src/fra_run.cpp"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
pairs = [
    ("#include <cmath>\n#include <limits>\n", "#include <cmath>\n#include <cstdio>\n#include <limits>\n"),
    ("    while (ring_write_count(&stream.ring) < end) {\n"
     "        if (stopped(run) || Clock::now() >= deadline) return false;\n"
     "        std::this_thread::sleep_for(4ms);\n"
     "    }\n",
     "    while (ring_write_count(&stream.ring) < end) {\n"
     "        if (stopped(run)) return false;\n"
     "        if (Clock::now() >= deadline) {  // the thread that writes the stream may be stalled: on the console\n"
     "            std::printf(\"FRA: a stream had written %llu of the %llu frames a step needs, 3 s after they were due; \"\n"
     "                        \"the render or capture thread that writes it may be stalled, or the device lost\\n\",\n"
     "                        static_cast<unsigned long long>(ring_write_count(&stream.ring)),\n"
     "                        static_cast<unsigned long long>(end));\n"
     "            std::fflush(stdout);\n"
     "            return false;\n"
     "        }\n"
     "        std::this_thread::sleep_for(4ms);\n"
     "    }\n"),
    ("        if (stopped(run) || Clock::now() >= deadline) {\n"
     "            finish(run, FRA_FAILED, \"The output did not start.\");\n",
     "        if (stopped(run) || Clock::now() >= deadline) {\n"
     "            if (!stopped(run)) {  // a render thread that takes no change for 3 s may be stalled: on the console\n"
     "                std::printf(\"FRA: the render thread took no start of the excitation within 3 s; it may be stalled, \"\n"
     "                            \"or the output stopped\\n\");\n"
     "                std::fflush(stdout);\n"
     "            }\n"
     "            finish(run, FRA_FAILED, \"The output did not start.\");\n"),
]
for old, new in pairs:
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} matches for {old[:60]!r}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("engine/src/fra_run.cpp: the two waits report a stall")
