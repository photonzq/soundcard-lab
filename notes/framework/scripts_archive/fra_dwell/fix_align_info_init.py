"""engine/src/fra_run.cpp: the Align delay run's FraResultInfo names dwell_max_s (0, no steps), the field results
layout 10 added (framework_plan.md, Section 90). GCC's -Wmissing-field-initializers flagged the initializer on the Linux
build; MSVC does not warn, and the value was zero either way.
Usage: python fix_align_info_init.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "engine/src/fra_run.cpp"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
old = """    run.info = {run.id, cfg.level_dbfs, 0.0, 0.0, 0.0, static_cast<uint32_t>(cfg.output),
                static_cast<uint32_t>(cfg.response), -1, 0u, 0u, 0u, 0.0, 0.0};"""
new = """    run.info = {run.id, cfg.level_dbfs, 0.0, 0.0, 0.0, static_cast<uint32_t>(cfg.output),
                static_cast<uint32_t>(cfg.response), -1, 0u, 0u, 0u, 0.0, 0.0, 0.0};  // no steps: no dwell"""
if s.count(old) != 1:
    raise SystemExit(f"{s.count(old)} occurrences of the Align delay's info")
p.write_bytes((s.replace(old, new).replace("\n", "\r\n") if crlf else s.replace(old, new)).encode("utf-8"))
print("engine/src/fra_run.cpp edited;", "CRLF" if crlf else "LF")
