"""The tables of performance_review.md, "The FFT engines and zlib on the Linux computer", written from the runs in the
folder given (fft_summary.py's and comp_summary.py's readers, the medians of the runs), so that no number is copied by
hand: the FFT table, the coders on the default persistence case, and the chosen coders on all four cases. A time after
the zero-run coding is the whole of what the gateway would pay: the zero-run coding plus the library on its output;
the time to decode is the library's decoding plus the zero-run decoding (compbench times them together).

    python make_tables.py <folder>        prints the tables as markdown
"""
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comp_summary  # noqa: E402
import fft_summary  # noqa: E402

FFT_LENGTHS = [16, 256, 1024, 2048, 8192, 32768, 131072, 524288, 1048576, 4194304]
FFT_COLUMNS = ["pocketfft", "pocketfft, no reordering", "FFTW 3.3.10", "PFFFT", "MKL 2025.0", "KissFFT"]

# (library in the runs, label, levels) for the default case's table
CODERS = [
    ("zlib 1.3", "zlib 1.3 (Ubuntu)", ["1", "4", "6", "9"]),
    ("zlib-ng 2.2.4", "zlib-ng 2.2.4", ["1", "4", "6", "9"]),
    ("libdeflate 1.22", "libdeflate 1.22", ["1", "4", "6", "9", "12"]),
    ("brotli 1.2.0", "brotli 1.2.0", ["1", "4", "6"]),
    ("zstd 1.5.7", "zstd 1.5.7", ["1", "3"]),
    ("LZ4 1.9.4", "LZ4 1.9.4", ["default"]),
]
# (library, level, label) for the four cases' table, all after the zero-run coding
CHOSEN = [
    ("zlib 1.3", "1", "zlib 1.3, level 1"),
    ("zlib-ng 2.2.4", "1", "zlib-ng 2.2.4, level 1"),
    ("libdeflate 1.22", "1", "libdeflate 1.22, level 1"),
    ("libdeflate 1.22", "6", "libdeflate 1.22, level 6"),
    ("brotli 1.2.0", "1", "brotli 1.2.0, quality 1"),
]


def num(v, digits=3):
    """v with `digits` significant digits; from 10 000 on, whole and with spaces between thousands (SI style)."""
    if v >= 10000:
        s = f"{v:,.0f}".replace(",", " ")
    elif v >= 1000:
        s = f"{v:.0f}"
    else:
        s = f"{v:.{digits}g}"
        if "e" in s:
            s = f"{v:.{digits}f}"
    return s


def fft_table(folder):
    _, table, _ = fft_summary.read_runs(folder)
    med = {k: statistics.median(v) for k, v in table.items()}
    head = "| $N$ | " + " | ".join(FFT_COLUMNS) + " |"
    rows = [head, "|" + "---|" * (len(FFT_COLUMNS) + 1)]
    for n in FFT_LENGTHS:
        ref = med[(n, "pocketfft")]
        cells = []
        for e in FFT_COLUMNS:
            if (n, e) not in med:
                cells.append("no plan")
            elif e == "pocketfft":
                cells.append(num(ref / 1000.0))
            else:
                cells.append(f"{num(med[(n, e)] / 1000.0)} ({ref / med[(n, e)]:.2f})")
        rows.append(f"| {num(n)} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def coder_table(folder, case):
    _, rows = comp_summary.read_runs(folder)
    med = comp_summary.medians(rows)
    zr = med[(case, "zero-run", "-", "raw")]
    out = ["| Library | Level | Raw picture: size (kB) | Code (ms) | Decode (ms) | After the zero-run coding: size (kB) | "
           "Code, both (ms) | Decode, both (ms) |", "|---|---|---|---|---|---|---|---|",
           f"| The gateway's zero-run coding alone | - | {zr['bytes'] / 1000:.1f} | {zr['code']:.3f} | "
           f"{zr['decode']:.3f} | - | - | - |"]
    for lib, label, levels in CODERS:
        for lv in levels:
            raw = med[(case, lib, lv, "raw")]
            z = med[(case, lib, lv, "zero-run")]
            out.append(f"| {label} | {lv} | {raw['bytes'] / 1000:.1f} | {raw['code']:.3f} | {raw['decode']:.3f} | "
                       f"{z['bytes'] / 1000:.1f} | {zr['code'] + z['code']:.3f} | {z['decode']:.3f} |")
    return "\n".join(out)


def cases_table(folder):
    _, rows = comp_summary.read_runs(folder)
    med = comp_summary.medians(rows)
    cases = comp_summary.CASES
    out = ["| Coding | " + " | ".join(comp_summary.CASE_NAMES[c] for c in cases) + " |",
           "|---|" + "---|" * len(cases)]
    cells = []
    for c in cases:
        z = med[(c, "zero-run", "-", "raw")]
        cells.append(f"{z['bytes'] / 1000:.1f} kB in {z['code']:.3f} ms")
    out.append("| The gateway's zero-run coding alone | " + " | ".join(cells) + " |")
    for lib, lv, label in CHOSEN:
        cells = []
        for c in cases:
            zr = med[(c, "zero-run", "-", "raw")]
            m = med[(c, lib, lv, "zero-run")]
            cells.append(f"{m['bytes'] / 1000:.1f} kB in {zr['code'] + m['code']:.3f} ms")
        out.append(f"| Zero-run, then {label} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def main():
    folder = Path(sys.argv[1])
    if list(folder.glob("fft_run_*.txt")):
        print(fft_table(folder), "\n")
    if list(folder.glob("comp_run_*.txt")):
        print(coder_table(folder, "records32_2ms"), "\n")
        print(cases_table(folder))


if __name__ == "__main__":
    main()


def welch_table(folder):
    """welchbench's runs (welch_run_*.txt): the median over the runs of the time of one spectrum segment of two
    channels and of its two transforms alone, and the transforms' share."""
    runs = {}
    for f in sorted(Path(folder).glob("welch_run_*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            p = line.split("  ")
            if len(p) != 6 or p[0] == "N":
                continue
            runs.setdefault((int(p[0]), float(p[1]), p[2] == "1"), []).append((float(p[3]), float(p[4])))
    out = [r"| $N$ | Overlap | Vector average | One segment of two channels ($\mu$s) | Its two transforms ($\mu$s) | "
           "Transforms' share |", "|---|---|---|---|---|---|"]
    for (n, o, v), r in runs.items():
        seg = statistics.median(x[0] for x in r)
        tr = statistics.median(x[1] for x in r)
        out.append(f"| {num(n)} | {o * 100:g} % | {'on' if v else 'off'} | {num(seg / 1000.0)} | {num(tr / 1000.0)} | "
                   f"{tr / seg * 100:.0f} % |")
    return "\n".join(out)


if __name__ == "__main__" and list(Path(sys.argv[1]).glob("welch_run_*.txt")):
    print("\n" + welch_table(Path(sys.argv[1])))
