"""Summarises the FFT engines' runs (performance_review.md, "The FFT engines and zlib on the Linux computer"): reads
fft_run_*.txt (fftbench's output, N = 2^8 to 2^22) and fft_small_*.txt (N = 2^4
to 2^7) in the folder given, takes for each length and engine the median over the runs of
the time per transform, and writes summary.txt there with
  - the medians, their spread (smallest and largest run) and each engine's speed against pocketfft as the engine
    calls it;
  - the share of a core that the transforms take for the spectrum's and the spectrogram's settings,
        eta = t(N) * fs / h,   h = round(N (1 - o)),
    t(N) the time of one transform of N values, fs the sample rate and o the overlap: fs / h transforms a second per
    channel, each taking t(N).

    python fft_summary.py <folder>
"""
import statistics
import sys
from pathlib import Path

ENGINES = ["pocketfft", "pocketfft, no reordering", "FFTW 3.3.10", "PFFFT", "KissFFT", "MKL 2025.0"]

# (view, what it is, N, overlap, fs in Hz). The spectrum runs in the engine on every channel (engine/src/live.cpp,
# welch_feed), N 1024 to 524288 and overlap up to 96.875 % (frontend/web/index.html, #nfft and #overlap; the gateway
# takes N up to 2^19, gateway/src/processing.cpp); the spectrogram runs in the gateway on one channel
# (gateway/src/main_page.cpp, spectrogram_feed), N 16 to 1048576 and overlap up to 87.5 % (#sg-nfft, #sg-overlap).
# Defaults: spectrum 8192 at 50 %, spectrogram 2048 at 75 % (the options marked selected).
SETTINGS = [
    ("Spectrum", "default", 8192, 0.5, 48000.0),
    ("Spectrum", "default at 192 kHz", 8192, 0.5, 192000.0),
    ("Spectrum", "shortest, most overlap", 1024, 0.96875, 192000.0),
    ("Spectrum", "longest, most overlap", 524288, 0.96875, 192000.0),
    ("Spectrogram", "default", 2048, 0.75, 48000.0),
    ("Spectrogram", "default at 192 kHz", 2048, 0.75, 192000.0),
    ("Spectrogram", "shortest, most overlap", 16, 0.875, 192000.0),
    ("Spectrogram", "256, most overlap", 256, 0.875, 192000.0),
    ("Spectrogram", "longest, most overlap", 1048576, 0.875, 192000.0),
]


def read_run(path):
    """{(N, engine): ns per transform} and {(N, engine): error} of one run."""
    times, errors = {}, {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or line.startswith("N "):
            continue
        parts = line.split("  ")
        if len(parts) != 5:
            continue
        n, engine = int(parts[0]), parts[1]
        times[(n, engine)] = float(parts[2])
        errors[(n, engine)] = float(parts[4])
    return times, errors


def read_runs(folder):
    files = sorted(Path(folder).glob("fft_run_*.txt")) + sorted(Path(folder).glob("fft_small_*.txt"))
    runs = [read_run(f) for f in files]
    keys = sorted(set().union(*[r[0].keys() for r in runs]))
    table = {k: [r[0][k] for r in runs if k in r[0]] for k in keys}
    worst_error = {k: max(r[1][k] for r in runs if k in r[1]) for k in keys}
    return files, table, worst_error


def round_half_even(x):
    return round(x)  # Python rounds halves to even, as the engine's round_half_even


def main():
    folder = Path(sys.argv[1])
    files, table, worst_error = read_runs(folder)
    lengths = sorted({k[0] for k in table})
    med = {k: statistics.median(v) for k, v in table.items()}
    out = [f"FFT engines, {len(files)} files ({', '.join(f.name for f in files)}); median ns per transform "
           "[smallest, largest run]; speed against pocketfft as the engine calls it; largest error against pocketfft",
           ""]
    for n in lengths:
        ref = med[(n, "pocketfft")]
        for e in ENGINES:
            if (n, e) not in med:
                continue
            v = table[(n, e)]
            out.append(f"{n:8d}  {e:26s} {med[(n, e)]:14.1f}  [{min(v):.1f}, {max(v):.1f}]  "
                       f"x{ref / med[(n, e)]:.2f}  err {worst_error[(n, e)]:.2e}")
        out.append("")
    out.append("Share of a core per channel, eta = t(N) fs / h, h = round(N (1 - o)), with the median times")
    out.append("view | setting | N | overlap | fs | h | transforms/s | " + " | ".join(ENGINES))
    for view, what, n, o, fs in SETTINGS:
        h = max(1, min(n, round_half_even(n * (1.0 - o))))
        rate = fs / h
        shares = []
        for e in ENGINES:
            shares.append(f"{100.0 * med[(n, e)] * 1e-9 * rate:.3f} %" if (n, e) in med else "-")
        out.append(f"{view} | {what} | {n} | {o} | {fs:.0f} | {h} | {rate:.2f} | " + " | ".join(shares))
    text = "\n".join(out) + "\n"
    (folder / "summary.txt").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
