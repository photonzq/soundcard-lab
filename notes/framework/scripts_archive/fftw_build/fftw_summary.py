"""Tables of plan Section 73 (FFTW behind fft.h), from the runs in research_records/fftw_build: the FFTW variants built
with CMake (fftwvar.sh: sizes, and fftwvar's planning and transform times), the engine's spectrum segment with
pocketfft and with FFTW (measure_fftw_engine.sh, welchbench_fftw.cpp: the median of three runs), FFTW's first
measurement of each length, and the programs' sizes. Writes summary.txt into the folder and prints the tables as
markdown.

    python fftw_summary.py <research_records/fftw_build>
"""
import statistics
import sys
from pathlib import Path

VARIANTS = [("none", "no SIMD"), ("sse2", "SSE2"), ("sse2_avx2", "SSE2 and AVX2"),
            ("sse2_avx_avx2", "SSE2, AVX and AVX2")]


def read_table(path, ncols):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == ncols and parts[0].isdigit():
            rows.append(parts)
    return rows


def variant_rows(folder):
    sizes = {}
    for line in (folder / "fftwvar_runs" / "sizes.txt").read_text(encoding="utf-8").splitlines():
        p = line.split()
        sizes[p[0]] = {p[i]: int(p[i + 1]) for i in range(1, len(p) - 1, 2)}
    empty = sizes["empty"]["stripped_program_bytes"]
    out = ["| FFTW's SIMD code | Library (MB) | Added to a stripped program (MB) | 8192 points, estimated ($\\mu$s) | "
           "measured ($\\mu$s) | 524288 points, estimated (ms) | measured (ms) |", "|---|---|---|---|---|---|---|"]
    for key, label in VARIANTS:
        t = {int(r[0]): r for r in read_table(folder / "fftwvar_runs" / f"run-{key}.txt", 6)}
        out.append(f"| {label} | {sizes[key]['library_bytes'] / 1e6:.2f} | "
                   f"{(sizes[key]['stripped_program_bytes'] - empty) / 1e6:.2f} | "
                   f"{float(t[8192][2]) / 1e3:.1f} | {float(t[8192][4]) / 1e3:.1f} | "
                   f"{float(t[524288][2]) / 1e6:.2f} | {float(t[524288][4]) / 1e6:.2f} |")
    return "\n".join(out)


def welch_runs(folder, stem):
    """{(N, overlap, vector): [ns per segment, ns of the transforms, ...]} over the runs of one kind."""
    runs = {}
    for f in sorted((folder / "fftw_engine").glob(f"welch_{stem}_*.txt")):
        for r in read_table(f, 7):
            runs.setdefault((int(r[0]), r[1], r[2]), []).append((float(r[4]), float(r[5])))
    return runs


def welch_rows(folder):
    poc, mea, est = welch_runs(folder, "pocketfft"), welch_runs(folder, "fftw_measured"), welch_runs(folder, "fftw_estimated")
    first = {(int(r[0]), r[1], r[2]): float(r[3]) for r in read_table(folder / "fftw_engine" / "welch_fftw_first.txt", 7)}
    med = lambda v, i: statistics.median(x[i] for x in v)
    out = ["| $N$ | Overlap | Vector average | pocketfft ($\\mu$s) | FFTW, estimated ($\\mu$s) | FFTW, measured ($\\mu$s) | "
           "Measured against pocketfft | First measurement (s) |", "|---|---|---|---|---|---|---|---|"]
    seen = set()
    for key in poc:
        n, o, v = key
        p, e, m = med(poc[key], 0), med(est[key], 0), med(mea[key], 0)
        # a length the run had measured already is planned from the wisdom in memory: no measurement of its own
        f = "from the wisdom" if n in seen else f"{first.get(key, float('nan')):.2f}"
        seen.add(n)
        out.append(f"| {n} | {float(o) * 100:g} % | {'on' if v == '1' else 'off'} | {p / 1e3:.1f} | {e / 1e3:.1f} | "
                   f"{m / 1e3:.1f} | {p / m:.2f} | {f} |")
    return "\n".join(out)


def size_rows(folder):
    sz = {}
    for line in (folder / "fftw_engine" / "sizes.txt").read_text(encoding="utf-8").splitlines():
        h, prog, full, stripped = line.split()
        sz[(h, prog)] = (int(full), int(stripped))
    out = ["| Program | Without FFTW and zlib-ng (MB) | With them (MB) | Added (MB) |", "|---|---|---|---|"]
    for prog in ("engine", "gateway", "recorder"):
        a, b = sz[("home2", prog)][1], sz[("home", prog)][1]
        out.append(f"| {prog} | {a / 1e6:.2f} | {b / 1e6:.2f} | {(b - a) / 1e6:.2f} |")
    return "\n".join(out)


def main():
    folder = Path(sys.argv[1])
    text = "\n\n".join([variant_rows(folder), welch_rows(folder), size_rows(folder)]) + "\n"
    (folder / "summary.txt").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
