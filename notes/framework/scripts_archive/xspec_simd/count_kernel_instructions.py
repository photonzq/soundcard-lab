"""The floating-point instructions of the cross-spectrum's accumulation kernels (xspec_scalar, xspec_sse2, xspec_avx and
the one bin's xspec_bin in engine/src/vector_kernels.cpp; framework_plan.md, Section 182) in a disassembly made by
MSVC's dumpbin /disasm (inspect_kernels_msvc.cmd), counted by mnemonic: multiplies, adds and subtracts, scalar or
packed, fused multiply-adds (which must be absent: the kernels keep the plain loop's separate multiplies and adds), and
the shuffles that split and join the interleaved complex values.

dumpbin names each function on a line of its own, its decorated name, then its declaration in parentheses, then a
colon, for example "?xspec_sse2@?A0x...@@YAXPEBN0PEAN11IN_N@Z (void __cdecl `anonymous namespace'::xspec_sse2(...)):",
and gives each instruction as "address: bytes  mnemonic operands".

Usage:  python count_kernel_instructions.py <disassembly>
"""
import re
import sys
from collections import Counter
from pathlib import Path

KERNELS = ("xspec_scalar", "xspec_sse2", "xspec_avx", "xspec_bin")
HEAD = re.compile(r"^(\S+)(?: \(.*\))?:\s*$")
INSN = re.compile(r"^\s+[0-9A-F]+: (?:[0-9A-F]{2} )+\s*([a-z][a-z0-9]*)\b")
KEEP = re.compile(r"^(v?(mul|add|sub)[sp]d|vfn?m(add|sub)\w*|v?unpck[lh]pd|vperm2f128|vinsertf128|vextractf128|"
                  r"v?shufpd|v?movlhps|v?movhlps)$")


def main():
    lines = Path(sys.argv[1]).read_text(encoding="latin-1").split("\n")
    counts = {k: Counter() for k in KERNELS}
    seen = {k: 0 for k in KERNELS}
    current = None
    for line in lines:
        head = HEAD.match(line)
        if head:
            name = head.group(1)
            current = next((k for k in KERNELS if f"?{k}@" in name), None)
            if current:
                seen[current] += 1
            continue
        if current is None:
            continue
        insn = INSN.match(line)
        if insn and KEEP.match(insn.group(1)):
            counts[current][insn.group(1)] += 1
    for k in KERNELS:
        items = ", ".join(f"{m} {n}" for m, n in sorted(counts[k].items()))
        fused = sum(n for m, n in counts[k].items() if m.startswith("vf"))
        print(f"{k} ({seen[k]} copies): {items or 'none found'}; fused multiply-adds: {fused}")


if __name__ == "__main__":
    main()
