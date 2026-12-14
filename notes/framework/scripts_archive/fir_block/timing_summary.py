"""The FIR timings of `engine/diagnostics/simd_checks --time` over its repeated runs (plan Section 71), written to
summary.txt in the records' folder:

  1. for each kernel and length, the minimum of the runs' times per output frame (each run's time is the median of
     seven), which estimates the time undisturbed by other programs, and the median of the runs;
  2. each kernel's speed relative to plan Section 64's kernel (the dot product with AVX, one output at a time), taken
     within each run and summarised by the median over the runs with the smallest and largest.

The kernels: "dot <kind>" for the dot product one output at a time, "block <kind>" for vk_fir_block over blocks of 256
frames. Argument: the folder of the runs (default notes/framework/research_records/fir_block, from the repository's
root).
"""
import re
import statistics
import sys
from pathlib import Path

LENGTHS = (31, 255, 1023, 4095)
BASE = "dot AVX"


def read_run(path):
    """{(kernel, taps): ns} of one run's output."""
    out = {}
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"FIR of\s+(\d+) taps, (.+?)\s*:\s+([\d.]+) ns/frame", line)
        if m:
            out[("dot " + m.group(2).strip(), int(m.group(1)))] = float(m.group(3))
            continue
        m = re.match(r"FIR block of\s+(\d+) taps, (.+?)\s*:\s+([\d.]+) ns/frame", line)
        if m:
            out[("block " + m.group(2).strip(), int(m.group(1)))] = float(m.group(3))
    return out


def kernels(runs):
    seen = []
    for run in runs:
        for k, _ in run:
            if k not in seen:
                seen.append(k)
    return seen


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "notes/framework/research_records/fir_block")
    files = sorted(folder.glob("simd_time_run_*.txt"))
    runs = [read_run(f) for f in files]
    head = f"{'kernel':22s}" + "".join(f"{t:>22d}" for t in LENGTHS)
    lines = [f"1. minimum and median of {len(files)} runs, ns per output frame", head]
    for k in kernels(runs):
        cells = ""
        for t in LENGTHS:
            xs = [r[(k, t)] for r in runs if (k, t) in r]
            cells += f"{min(xs):10.2f} /{statistics.median(xs):8.1f}  " if xs else " " * 22
        lines.append(f"{k:22s}{cells}")
    lines += ["", f"2. speed relative to '{BASE}' within each run: median [smallest, largest]", head]
    for k in kernels(runs):
        cells = ""
        for t in LENGTHS:
            r = [run[(BASE, t)] / run[(k, t)] for run in runs if (k, t) in run and (BASE, t) in run]
            cells += f"{statistics.median(r):8.2f} [{min(r):4.2f}, {max(r):4.2f}]  " if r else " " * 22
        lines.append(f"{k:22s}{cells}")
    text = "\n".join(lines) + "\n"
    (folder / "summary.txt").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
