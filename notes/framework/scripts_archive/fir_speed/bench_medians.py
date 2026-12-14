"""The FIR kernel benchmark (bench_fir.cpp beside this script) over its repeated runs, as performance_review.md ("The FIR
filters' arithmetic") gives it, written to medians.txt in the records' folder:

  1. for each variant and length, the minimum of the runs' times (each run's time is itself the median of seven), which
     estimates the time undisturbed by other programs, since they can only add time, and the median of the runs;
  2. each variant's speed relative to the engine's kernel, taken within each run (all variants of a run are timed one
     after the other within seconds, so a slower or faster spell of the computer affects them alike) and summarised by
     the median over the runs with the smallest and largest;
  3. the speed FMA gives within each kernel, the same loop without and with it, summarised the same way.

Argument: the folder of the runs (default notes/framework/research_records/fir_speed, from the repository's root).
"""
import re
import statistics
import sys
from pathlib import Path

LENGTHS = (31, 255, 1023, 4095)
ENGINE = "AVX, 2 acc (engine)"
FMA_PAIRS = [("AVX, 2 acc, FMA's loop", "AVX+FMA, 2 acc", "FMA, dot product, 2 acc"),
             ("AVX, 4 acc", "AVX+FMA, 4 acc", "FMA, dot product, 4 acc"),
             ("AVX, 8 acc", "AVX+FMA, 8 acc", "FMA, dot product, 8 acc"),
             ("32 outputs/pass, no FMA", "32 outputs/pass, FMA", "FMA, 32 outputs per pass")]


def read_run(path):
    """{(variant, taps): ns} of one run's output."""
    out, taps = {}, None
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"(\d+) taps$", line.strip())
        if m:
            taps = int(m.group(1))
            continue
        m = re.match(r"\s+(.+?)\s{2,}([\d.]+) ns/frame", line)
        if m and taps:
            out[(m.group(1).strip(), taps)] = float(m.group(2))
    return out


def read_runs(folder):
    """{variant: {taps: [ns, ...]}} from every bench_run_*.txt in the folder, in the order the variants appear."""
    table = {}
    for run in [read_run(f) for f in sorted(Path(folder).glob("bench_run_*.txt"))]:
        for (v, t), ns in run.items():
            table.setdefault(v, {}).setdefault(t, []).append(ns)
    return table


def paired(runs, num, den):
    """{taps: (median, min, max)} of time(num) / time(den) taken within each run."""
    out = {}
    for t in LENGTHS:
        r = [d[(num, t)] / d[(den, t)] for d in runs if (num, t) in d and (den, t) in d]
        if r:
            out[t] = (statistics.median(r), min(r), max(r))
    return out


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "notes/framework/research_records/fir_speed")
    files = sorted(folder.glob("bench_run_*.txt"))
    runs = [read_run(f) for f in files]
    table = read_runs(folder)
    head = f"{'variant':26s}" + "".join(f"{t:>22d}" for t in LENGTHS)
    lines = [f"1. minimum and median of {len(files)} runs, ns per output frame", head]
    for v, per in table.items():
        lines.append(f"{v:26s}" + "".join(f"{min(per[t]):10.2f} /{statistics.median(per[t]):8.1f}  " if t in per
                                          else " " * 22 for t in LENGTHS))
    lines += ["", "2. speed relative to the engine's kernel within each run: median [smallest, largest]", head]
    for v in table:
        r = paired(runs, ENGINE, v)
        lines.append(f"{v:26s}" + "".join(f"{r[t][0]:8.2f} [{r[t][1]:4.2f}, {r[t][2]:4.2f}]  " if t in r else " " * 22
                                          for t in LENGTHS))
    lines += ["", "3. speed FMA gives within each kernel (the same loop without and with it): median [smallest, largest]",
              head]
    for a, b, name in FMA_PAIRS:
        r = paired(runs, a, b)
        lines.append(f"{name:26s}" + "".join(f"{r[t][0]:8.2f} [{r[t][1]:4.2f}, {r[t][2]:4.2f}]  " if t in r
                                             else " " * 22 for t in LENGTHS))
    text = "\n".join(lines) + "\n"
    (folder / "medians.txt").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
