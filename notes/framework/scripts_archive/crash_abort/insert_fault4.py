"""interfaces.md, Section 38.1: the further probe of fault 4 (fault4_text.md, beside this script) after the list of
faults; and the scripts archive's index rows. Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
p = root / "notes/framework/interfaces.md"
t = p.read_text(encoding="utf-8")
assert "**Fault 4 probed further.**" not in t
anchor = ("   cannot be reported from inside the process. On Linux an overflow of a thread other than the main one is not reported,\n"
          "   since only the main thread has the handler's stack.\n")
assert t.count(anchor) == 1
t = t.replace(anchor, anchor + "\n" + (here / "fault4_text.md").read_text(encoding="utf-8").rstrip("\n") + "\n")
p.write_text(t, encoding="utf-8")
r = root / "notes/framework/scripts_archive/README.md"
u = r.read_text(encoding="utf-8").rstrip("\n")
assert "crash_abort/" not in u
u += """

## Which endings the crash report misses (`crash_abort/`, interfaces.md Section 38.1, fault 4)

| Script | What it did | Status |
|---|---|---|
| `crash_abort/crash_abort_probe.cpp` | A program with the repository's crash report built in, ended in one of six ways (null write, `abort()`, an exception out of a `noexcept` function, an exception escaping a thread, a pure virtual call, an invalid C library argument); a second argument `handlers` adds a plain SIGABRT handler and an invalid-parameter handler. | Current |
| `crash_abort/crash_abort_probe.ps1` | Builds the probe with MSVC into a folder given as argument and runs every way, without and with the plain handlers; prints whether a report came and the exit code. Run from the repository root. | Current |
| `crash_abort/crash_abort_probe.sh` | The same on Linux with g++. Arguments: the repository root, an output folder. | Current |
| `crash_abort/fault4_text.md`, `crash_abort/insert_fault4.py` | The text added to interfaces.md Section 38.1 after the faults, and its insertion with these rows. Argument: the repository root. | Historical |
| `crash_abort/commit_fault4.py` | The commit of the text, the output and these scripts through a temporary index. | Historical |
"""
r.write_text(u + "\n", encoding="utf-8")
print("inserted")
