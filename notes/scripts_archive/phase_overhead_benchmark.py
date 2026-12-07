"""Short benchmark (a few seconds): the per-sample cost of generating a lock-in reference from the sample index.

Each variant runs the mixing core of a lock-in over 10 s of one 192 kHz channel (1.92 million samples, 64-bit
floats): it forms the reference phase of every sample and accumulates I += x cos(phi), Q += x sin(phi). The loops are
compiled with numba, which stands in for C here because no C compiler is installed on this machine; the per-sample
times are of the order a C loop would give, not a measurement of C. Each variant runs 7 times and the fastest run is
reported, as nanoseconds per sample and as a share of one core at 192 kHz.

  baseline                 I += x, Q += x                     (the loop and the memory traffic alone)
  float64 accumulator      phi += dphi, wrapped; sin, cos
  64-bit integer NCO       A += D (wraps modulo 2^64); phi = A * 2 pi / 2^64; sin, cos
  index, float64           phi = 2 pi frac(n f_r / f_s) from the sample index n; sin, cos
  64-bit NCO, table        A += D; the top 12 bits index a 4096-entry cosine table (sine from the same table)

All variants are checked against the float64-from-index result: the I and Q sums must agree to the stated tolerance
(the table variant to its phase quantisation). Writes ../research_records/phase_overhead_benchmark_output.txt.
Run:  python phase_overhead_benchmark.py
"""
import platform
import sys
import time
from pathlib import Path

import numba
import numpy as np

FS = 192_000
FR = 1234.5678
N = FS * 10
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "research_records" / "phase_overhead_benchmark_output.txt"
D64 = np.uint64(int(round(FR / FS * 2 ** 64)))
K = 2 * np.pi / 2.0 ** 64
TAB = np.cos(2 * np.pi * np.arange(4096) / 4096)


@numba.njit
def baseline(x):
    i = 0.0
    q = 0.0
    for n in range(x.size):
        i += x[n]
        q += x[n]
    return i, q


@numba.njit
def float_acc(x, dphi):
    i = 0.0
    q = 0.0
    phi = 0.0
    two_pi = 2 * np.pi
    for n in range(x.size):
        i += x[n] * np.cos(phi)
        q += x[n] * np.sin(phi)
        phi += dphi
        if phi >= two_pi:
            phi -= two_pi
    return i, q


@numba.njit
def int_nco(x, d, k):
    i = 0.0
    q = 0.0
    a = np.uint64(0)
    for n in range(x.size):
        phi = a * k
        i += x[n] * np.cos(phi)
        q += x[n] * np.sin(phi)
        a += d
    return i, q


@numba.njit
def from_index(x, ratio):
    i = 0.0
    q = 0.0
    two_pi = 2 * np.pi
    for n in range(x.size):
        c = n * ratio
        phi = two_pi * (c - np.floor(c))
        i += x[n] * np.cos(phi)
        q += x[n] * np.sin(phi)
    return i, q


@numba.njit
def nco_table(x, d, tab):
    i = 0.0
    q = 0.0
    a = np.uint64(0)
    for n in range(x.size):
        idx = np.int64(a >> np.uint64(52))
        i += x[n] * tab[idx]
        q += x[n] * tab[(idx - 1024) & 4095]      # cos(phi - pi/2) = sin(phi)
        a += d
    return i, q


def best(fn, *args):
    fn(*args)                              # compile
    t = []
    for _ in range(7):
        t0 = time.perf_counter()
        out = fn(*args)
        t.append(time.perf_counter() - t0)
    return min(t), out


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    rng = np.random.default_rng(12)
    n = np.arange(N)
    x = np.cos(2 * np.pi * FR * n / FS + 0.3) + 0.1 * rng.standard_normal(N)
    dphi = 2 * np.pi * float(D64) / 2 ** 64
    ratio = float(D64) / 2 ** 64
    runs = [
        ("baseline: loop and memory only", best(baseline, x)),
        ("float64 accumulator, sin and cos", best(float_acc, x, dphi)),
        ("64-bit integer NCO, sin and cos", best(int_nco, x, D64, K)),
        ("float64 from the sample index, sin and cos", best(from_index, x, ratio)),
        ("64-bit integer NCO, 4096-entry table", best(nco_table, x, D64, TAB)),
    ]
    ref_i, ref_q = runs[3][1][1]
    lines = [f"Python {platform.python_version()} | numba {numba.__version__} | numpy {np.__version__} | "
             f"CPU: {platform.processor()}",
             f"{N} samples (10 s of one channel at 192 kHz), f_r = {FR} Hz; fastest of 7 runs",
             f"{'variant':<46s} {'ns/sample':>10s} {'share of one core at 192 kHz':>30s}"]
    for name, (t, _) in runs:
        lines.append(f"{name:<46s} {t / N * 1e9:10.2f} {100 * t / 10:29.3f} %")
    lines.append("checks (I and Q sums against the float64-from-index variant):")
    for name, (_, (i, q)) in runs[1:]:
        tol = 2e-3 * N if "table" in name else 1e-6 * N
        err = max(abs(i - ref_i), abs(q - ref_q))
        lines.append(f"   {'ok  ' if err <= tol else 'FAIL'} {name}: max difference {err:.3e}, tolerance {tol:.3e}"
                     f" (I = {i:.6e}, Q = {q:.6e})")
    text = "\n".join(lines)
    print(text)
    OUT.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
