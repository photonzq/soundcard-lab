"""The accumulation loop's instructions in MSVC's listings of engine/src/xspectrum.cpp (framework_plan.md, Section 182),
as inspect_codegen_msvc.cmd makes them with /FAs (the source lines interleaved with the instructions): for each
listing, the instructions between the source line of the loop's first statement ("double xr = s->xs[2 * k]") and the
source line after the loop ("if (s->cfg.average == AVG_NONE) s->segments = 1"), wherever the compiler placed a copy
(accumulate is inlined where it is called), with the count of scalar double multiplies (mulsd, vmulsd), packed ones
(mulpd, vmulpd) and fused multiply-adds (vfmadd..., vfmsub..., vfnmadd..., vfnmsub...). Also the vectorizer's messages
for the loop's line from /Qvec-report:2.

Usage:  python inspect_codegen_listing.py <scratch folder>
"""
import re
import sys
from pathlib import Path

FIRST = "double xr = s->xs[2 * k]"
AFTER = "if (s->cfg.average == AVG_NONE) s->segments = 1"
KINDS = {"scalar multiply": re.compile(r"\b(v?mulsd)\b"), "packed multiply": re.compile(r"\b(v?mulpd)\b"),
         "fused multiply-add": re.compile(r"\b(vf(n?m)(add|sub)\d{3}[sp]d)\b")}


def loop_copies(lines):
    """Each stretch of instructions from the loop's first source line to the source line after the loop."""
    out, cur = [], None
    for line in lines:
        if FIRST in line and line.lstrip().startswith(";"):
            cur = []
            continue
        if cur is not None and AFTER in line and line.lstrip().startswith(";"):
            out.append(cur)
            cur = None
            continue
        if cur is not None and not line.lstrip().startswith(";"):
            cur.append(line.strip())
    return out


def main():
    folder = Path(sys.argv[1])
    for name in ("xspectrum_O2.asm", "xspectrum_O2_AVX2.asm"):
        lines = (folder / name).read_text(encoding="latin-1").split("\n")
        copies = loop_copies(lines)
        print(f"{name}: {len(copies)} copies of the loop")
        for i, c in enumerate(copies):
            counts = {k: sum(1 for s in c if rx.search(s)) for k, rx in KINDS.items()}
            print(f"  copy {i + 1}: {len(c)} instructions; " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    report = (folder / "xspectrum_vec_report.txt").read_text(encoding="latin-1").split("\n")
    print("vectorizer messages:")
    for line in report:
        if "xspectrum.cpp" in line and ("loop" in line.lower() or "vectoriz" in line.lower()):
            print("  " + line.strip()[-160:])


if __name__ == "__main__":
    main()
