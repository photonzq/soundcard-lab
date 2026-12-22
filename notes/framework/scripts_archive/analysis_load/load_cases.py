"""The numbers of plan Section 132 (Eqs. 509 to 512, Table 330): the share of one core the engine's spectrum takes for C
channels at f_s, eta = C f_s c(N) / h (Eq. 509), with the cost of one channel's segment c(N) computed for FFTW from the
measured times of performance_review.md (Eq. 510), the bytes a second the overlap's copy moves (Eq. 511), and the hop
each case of a limit allows. Inputs, all from performance_review.md:

- welchbench (section "The transforms are also most of what a spectrum segment costs"): one segment of two channels with
  HFT144D, latest segment only, and its two pocketfft transforms, in microseconds: 1024 points 10.6 and 6.83; 8192
  points 123.4 and 83.8 (the text's figure; the table rounds it to 123); 524 288 points 13 812 and 11 322;
- the FFT engines' table (section "pocketfft takes about three times as long ..."): one real forward transform with
  FFTW 3.3.10, in microseconds: 1024 points 0.977, 8192 points 12.4, 524 288 points 2002.

No arguments; prints the table's rows and writes them to ../../research_records/analysis_load/local/load_cases.txt.
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent.parent / "research_records" / "analysis_load" / "local" / "load_cases.txt"

# N: (two-channel segment, its two pocketfft transforms, one FFTW transform), microseconds
MEASURED = {1024: (10.6, 6.83, 0.977), 8192: (123.4, 83.8, 12.4), 524288: (13812.0, 11322.0, 2002.0)}
C, FS = 8, 192000.0


def c_fftw(n):
    s2, t2, tf = MEASURED[n]
    return (s2 - t2) / 2.0 + tf  # Eq. 510, microseconds a channel


def c_pocket(n):
    s2, t2, _ = MEASURED[n]
    return s2 / 2.0


def eta(n, h, c_us):
    return C * FS * c_us * 1e-6 / h  # Eq. 509


def copy_rate(n, h):
    return 4.0 * C * FS * (n - h) / h  # Eq. 511, bytes a second


def main():
    rows = []
    rows.append("Eq. 510, c(N) for FFTW and pocketfft, microseconds a channel:")
    for n in MEASURED:
        rows.append(f"  N = {n}: FFTW {c_fftw(n):.3f}, pocketfft {c_pocket(n):.3f}")
    rows.append(f"Eq. 509 at C = {C}, f_s = {FS:.0f} Hz; Eq. 511 the overlap copy:")
    for n in MEASURED:
        cases = [("pages' highest overlap, h = N/32", n // 32), ("least hop N/64", n // 64),
                 ("least hop 1 ms, h = 192", 192), ("API's extreme, h = 1", 1)]
        for name, h in cases:
            rows.append(f"  N = {n:6d}, {name:32s}: h = {h:6d}, eta FFTW = {100 * eta(n, h, c_fftw(n)):10.2f} %, "
                        f"pocketfft = {100 * eta(n, h, c_pocket(n)):10.2f} %, copy = {copy_rate(n, h) / 1e6:10.1f} MB/s")
    rows.append("The least hop that keeps eta at or below a share s with FFTW (Eq. 512, h >= C f_s c(N) / s):")
    for n in MEASURED:
        for s in (0.25, 0.5):
            h = C * FS * c_fftw(n) * 1e-6 / s
            rows.append(f"  N = {n:6d}, s = {s:.2f}: h >= {h:9.1f}, overlap <= {100 * (1 - h / n):7.3f} %")
    text = "\n".join(rows) + "\n"
    print(text, end="")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
