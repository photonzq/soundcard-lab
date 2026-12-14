"""Summarises compbench's runs (performance_review.md, "The FFT engines and zlib on the Linux computer"): reads
comp_run_<k>_<binary>.txt in the folder given (one file per run and per library build), takes for each case, library,
level and input the median over the runs of the times to code and to decode one picture (the coded size is the same in
every run), and writes comp_summary.txt there with
  - every coder on every case: the mean coded size, its ratio to the zero-run coding's, the times, and the share of a
    core that coding takes at 10 pictures a second (code_ms * 10 / 1000);
  - the cases side by side for the coders the note's tables show.

    python comp_summary.py <folder>
"""
import statistics
import sys
from collections import defaultdict
from pathlib import Path

CASES = ["records32_2ms", "records32_2ms_sample_map", "records32_1ms", "infinite_2ms"]
CASE_NAMES = {"records32_2ms": "32 traces, 2 ms", "records32_2ms_sample_map": "32 traces per sample, colour map",
              "records32_1ms": "32 traces, 1 ms", "infinite_2ms": "Infinite, 2 ms"}
PICTURE_BYTES = 511584
PICTURES_PER_S = 10.0


def read_runs(folder):
    """{(case, library, level, input): {"bytes": [...], "code": [...], "decode": [...]}} over every run file."""
    rows = defaultdict(lambda: {"bytes": [], "code": [], "decode": []})
    files = sorted(Path(folder).glob("comp_run_*.txt"))
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            parts = line.split("  ")
            if len(parts) != 7 or parts[0] == "case":
                continue
            case, lib, level, inp = parts[:4]
            r = rows[(case, lib, level, inp)]
            r["bytes"].append(float(parts[4]))
            r["code"].append(float(parts[5]))
            r["decode"].append(float(parts[6]))
    return files, rows


def medians(rows):
    out = {}
    for k, r in rows.items():
        out[k] = {"bytes": statistics.median(r["bytes"]), "code": statistics.median(r["code"]),
                  "decode": statistics.median(r["decode"]), "runs": len(r["code"]),
                  "code_range": (min(r["code"]), max(r["code"])), "bytes_spread": max(r["bytes"]) - min(r["bytes"])}
    return out


def main():
    folder = Path(sys.argv[1])
    files, rows = read_runs(folder)
    med = medians(rows)
    keys = sorted(med, key=lambda k: (CASES.index(k[0]), k[3] != "raw", k[1], int(k[2]) if k[2].isdigit() else 0))
    out = [f"compbench, {len(files)} files; picture {PICTURE_BYTES} bytes; medians over the runs", ""]
    for case in CASES:
        zr = med[(case, "zero-run", "-", "raw")]["bytes"]
        out.append(f"{CASE_NAMES[case]} ({case})")
        out.append("library | level | input | mean bytes | / zero-run | code ms [min, max] | decode ms | "
                   f"core % at {PICTURES_PER_S:.0f}/s | runs | size spread")
        for k in keys:
            if k[0] != case:
                continue
            m = med[k]
            out.append(f"{k[1]} | {k[2]} | {k[3]} | {m['bytes']:.0f} | {m['bytes'] / zr:.3f} | "
                       f"{m['code']:.4f} [{m['code_range'][0]:.4f}, {m['code_range'][1]:.4f}] | {m['decode']:.4f} | "
                       f"{m['code'] * PICTURES_PER_S / 1000.0 * 100.0:.3f} | {m['runs']} | {m['bytes_spread']:.0f}")
        out.append("")
    text = "\n".join(out) + "\n"
    (folder / "comp_summary.txt").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
