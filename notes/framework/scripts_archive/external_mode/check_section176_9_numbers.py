"""Numbers of the plan's 176.9 (a long free run of the external mode), each printed as value, reference, error and
tolerance where a reference exists, and Table 405's rows; no asserts.

1. The overlap correlation of the periodic Hann window at half a segment, OC(N/2) = 1/6 (Eq. 578), and the equivalent
   count of m segments at 50 % overlap, m / (1 + 2 (1 - 1/m) OC^2) (plan Eq. 403), which tends to 18/19 of m.
2. The input ring: 10 s rounded up to a power of two of frames (engine_main.cpp, --ring-seconds; live.h).
3. Table 405: for a Minimum dwell of 50 ms, 100 ms, 1 s and 5 s at 48 kHz, the segment (nfft the power of two at or
   above dwell x fs), its resolution, the bins from 20 Hz to 20 kHz, segments and equivalent segments per hour at a
   hop of nfft/2, the cross-spectrum's memory (xspectrum.cpp, xspec_init: 48 nfft + 32 bins + 32 bytes, see below),
   the windows of 128 columns (kFraWindowColumns) that one table takes, the refresh by round-robin windows at the
   gateway's 0.25 s poll, by windows fetched one per 1/30 s tick, and the gateway's spacing of its messages to the page
   for a partial table, 2.5e-4 s per column (gateway/src/fra.cpp).
4. The running mean's rounding after eight hours of 8192-point segments.
Run:  python check_section176_9_numbers.py
"""
import math

import numpy as np

rows = []


def check(name, value, reference, tol):
    rows.append((name, value, reference, value - reference, tol, abs(value - reference) <= tol))


# 1. Overlap correlation and equivalent count
for N in (64, 4096, 65536):
    n = np.arange(N)
    w = np.sin(np.pi * n / N) ** 2  # periodic Hann
    oc = np.sum(w[: N // 2] * w[N // 2:]) / np.sum(w * w)
    check(f"OC(N/2), periodic Hann, N = {N}", oc, 1 / 6, 1e-12)
rho = 1 / 36
check("equivalent count / m at m = 10", 1 / (1 + 2 * (1 - 1 / 10) * rho), 1 / 1.05, 1e-12)
for m in (100, 10_000):
    check(f"equivalent count / m at m = {m}, against 18/19", 1 / (1 + 2 * (1 - 1 / m) * rho), 18 / 19, 1e-3)
check("independent records per segment length of time", 2 * 18 / 19, 36 / 19, 1e-12)

# 2. The ring
for fs in (44100, 48000, 96000):
    cap = 1 << math.ceil(math.log2(10 * fs))
    check(f"ring at {fs} Hz, s", cap / fs, {44100: 11.89, 48000: 10.92, 96000: 10.92}[fs], 0.005)

# 3. Table 405
fs = 48000
print(f"{'dwell':>7} {'nfft':>7} {'seg s':>7} {'df Hz':>7} {'bins':>7} {'seg/h':>8} {'equiv/h':>8} "
      f"{'mem MB':>7} {'windows':>7} {'rr s':>7} {'tick s':>7} {'page s':>7}")
for dwell in (0.05, 0.1, 1.0, 5.0):
    nfft = 1 << math.ceil(math.log2(dwell * fs))
    df = fs / nfft
    bins = math.floor(20000 / df) - math.ceil(20 / df) + 1
    per_hour = 3600 * fs / (nfft / 2)
    equiv = per_hour / (1 + 2 * (1 - 1 / per_hour) * rho)
    mem = (48 * nfft + 32 * (nfft // 2 + 1) + 32) / 1e6
    windows = math.ceil(bins / 128)
    print(f"{dwell:7.2f} {nfft:7d} {nfft / fs:7.3f} {df:7.3f} {bins:7d} {per_hour:8.0f} {equiv:8.0f} {mem:7.2f} "
          f"{windows:7d} {windows * 0.25:7.2f} {windows / 30:7.2f} {2.5e-4 * bins:7.2f}")
# xspec_init's allocations: window n doubles, xseg and yseg n floats each, buf and work n doubles each, xs and ys n + 2
# doubles each, gxx and gyy bins doubles each, gxy 2 bins doubles: 8n + 8n + 16n + 16n + 32 + 16 bins + 16 bins bytes.
n, b = 8192, 4097
check("xspec_init bytes at nfft 8192", 8 * n + 4 * n * 2 + 8 * n * 2 + 8 * (n + 2) * 2 + 8 * b * 2 + 16 * b,
      48 * n + 32 * b + 32, 0)

# 4. Rounding of the running mean
segments = 8 * 3600 * fs / 4096
check("8 h of 8192-point segments at 50 % overlap", segments, 337500, 0)
check("rounding after them, relative (2^-53 sqrt(m))", 2.0 ** -53 * math.sqrt(segments), 6.4e-14, 1e-15)

# The table's size in a slot of its own: 13 rows of float per bin
for bins in (3410, 109117):
    print(f"slot of 13 float rows for {bins} bins: {13 * 4 * bins / 1e6:.2f} MB")
# The longest segment a free run takes sizes the slot: nfft / 2 + 1 bins (any band up to Nyquist), 13 float rows
for power in (16, 17, 18):
    nfft = 1 << power
    print(f"longest segment 2^{power} = {nfft} points: {nfft / 48000:.3f} s at 48 kHz, "
          f"{48000 / nfft:.4f} Hz, slot {13 * 4 * (nfft // 2 + 1) / 1e6:.2f} MB")
check("slot for 2^17 points, MB", 13 * 4 * (2 ** 16 + 1) / 1e6, 3.41, 0.005)
# the worst-case (linear) growth of the running mean's rounding, beside the random-walk one above
check("rounding after 337 500 segments at worst (2^-53 m)", 2.0 ** -53 * segments, 3.75e-11, 1e-13)

width = max(len(r[0]) for r in rows)
print(f"{'check':<{width}}  {'value':>12}  {'reference':>12}  {'error':>10}  {'tol':>8}  ok")
for name, value, reference, err, tol, ok in rows:
    print(f"{name:<{width}}  {value:12.6g}  {reference:12.6g}  {err:10.3g}  {tol:8.3g}  {'yes' if ok else 'NO'}")
print(f"{sum(r[5] for r in rows)} of {len(rows)} within tolerance")
