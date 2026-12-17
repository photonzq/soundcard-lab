"""Insert the FRA delay-alignment check (dsp_check_fra_alignment.cpp.txt, beside this script) into
engine/diagnostics/dsp_checks.cpp after check_fra_replies, call it after check_fra_replies(), and include xcorr.h.
Run from the repository's root: python insert_dsp_check.py engine/diagnostics/dsp_checks.cpp"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
block = (pathlib.Path(__file__).with_name("dsp_check_fra_alignment.cpp.txt").read_text(encoding="utf-8")
         .replace("\r\n", "\n"))


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"expected one {old[:70]!r}, found {n}")
    s = s.replace(old, new)


rep('#include "xspectrum.h"\n', '#include "xcorr.h"\n#include "xspectrum.h"\n')
anchor = "\n// The live retune of a fixed oscillator (command 76, LOCKIN_RETUNE"
rep(anchor, block.rstrip("\n") + "\n" + anchor)
rep("    check_fra_replies();\n", "    check_fra_replies();\n    check_fra_alignment();\n")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("inserted;", "crlf" if crlf else "lf")
