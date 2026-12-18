"""Runs crash_kinds.exe (Windows) or crash_kinds (Linux) once per crash kind without and with the crash report and
prints the exit code (Windows, hexadecimal) or status (Linux) and the report's line count (interfaces.md, Section 38.1).

Usage: python crash_kinds_run.py <the built program>"""
import subprocess
import sys

KINDS = ["null", "thread", "divide", "throw", "abort", "heap", "overflow", "overflow-thread"]
exe = sys.argv[1]
for k in KINDS:
    out = []
    for mode in ("plain-" + k, k):
        r = subprocess.run([exe, mode], capture_output=True, text=True, timeout=60)
        lines = [ln for ln in r.stderr.splitlines() if ln.strip()]
        code = f"0x{r.returncode & 0xFFFFFFFF:08X}" if sys.platform == "win32" else str(r.returncode)
        out.append(f"{code} ({len(lines)} lines)")
    print(f"{k:16s} without the report {out[0]:24s} with it {out[1]}")
