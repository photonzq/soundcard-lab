"""Checks of the offset estimator (frontend/scm_client/delta.py; framework_plan.md, Section 24.5) on synthetic signals,
without an engine and without sound: the correlation's lag with a fractional delay, noise and an echo; the peak ratio
and the quality; the offset through fine_offset on stand-in rings; the coarse value from stand-in block records; and a
peak outside the window reported at its edge. Each check prints its value, the reference, the error and the
tolerance.

    python frontend/checks/delta_check.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scm_client import delta as D  # noqa: E402
from scm_client import layout as L  # noqa: E402

FAILED = []
FS = 48_000


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_at_least(name, value, minimum):
    ok = value >= minimum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at least {minimum:.4g}")


def delayed(x, d, n):
    """x delayed by d frames (fraction included) into n frames, by a linear phase in the frequency domain; x is
    padded so that the delay does not wrap."""
    m = 1
    while m < n + len(x):
        m <<= 1
    X = np.fft.rfft(x, m)
    k = np.arange(len(X))
    return np.fft.irfft(X * np.exp(-2j * np.pi * k * d / m), m)[:n]


class Ring:
    """A stand-in for a stream mapping: the members that scm_client.reader.copy_range and delta.recent_records use."""

    def __init__(self, samples, blocks=()):
        self.samples = np.asarray(samples, dtype=np.float32).reshape(len(samples), -1)
        self.capacity = 1 << int(np.ceil(np.log2(len(samples) + 1)))
        pad = np.zeros((self.capacity - len(samples), self.samples.shape[1]), dtype=np.float32)
        self.samples = np.concatenate([self.samples, pad])
        self.largest_write = 0
        self.count = len(samples)
        self.block_capacity = 64
        self.blocks = np.zeros(self.block_capacity, dtype=L.BLOCK_RECORD)
        for j, (first, pos, qpc, frames, flags) in enumerate(blocks):
            self.blocks[j] = (first, pos, qpc, frames, flags)
        self.nblocks = len(blocks)

    def write_count(self):
        return self.count

    def block_count(self):
        return self.nblocks


def main():
    rng = np.random.default_rng(7)
    print("correlation with a fractional delay, noise and an echo")
    x = rng.standard_normal(12_000)
    true_lag = 1234.3
    y = delayed(x, true_lag, 20_000) + 0.3 * delayed(x, true_lag + 200, 20_000)
    y += 0.1 * rng.standard_normal(len(y))  # 20 dB below the direct sound
    r = D.correlate(x, y, 0, 4000, guard=24)
    check("lag (frames)", r["lag"], true_lag, 0.05)
    check_at_least("peak over the next peak (the echo is 0.3 of the direct sound)", r["ratio"], 3.0)
    check_at_least("quality", r["quality"], 0.8)
    check("peak not at the window's edge (1 = at the edge)", float(r["at_edge"]), 0.0, 0)

    print("fractional delay with either loopback polarity")
    true_lag = 120.35
    x = np.pad(np.random.default_rng(91).standard_normal(6144) * np.hanning(6144), 1024)
    y = delayed(x, true_lag, len(x))
    for sign in (1, -1):
        r = D.correlate(x, sign * y, 100, 140, guard=4)
        check(f"lag for polarity {sign:+d} (frames)", r["lag"], true_lag, 0.005)
        check(f"signed peak for polarity {sign:+d}", np.sign(r["peak"]), sign, 0.0)

    print("offset through fine_offset on stand-in rings")
    burst = rng.standard_normal(FS // 2)
    out = np.zeros(4 * FS)  # the real rings hold 10 s; this one holds 4 s, room for a 1 s window
    start = 3 * FS // 2
    out[start:start + len(burst)] = burst
    true_delta = 4900.6
    inp = delayed(out, true_delta, 4 * FS) + 0.05 * rng.standard_normal(4 * FS)
    o, i = Ring(out), Ring(inp)
    res = D.fine_offset(o, i, 0, 0, start, len(burst), coarse=4890.0, window=int(0.25 * FS), guard=24)
    check("offset (frames)", res["delta"], true_delta, 0.05)
    check_at_least("peak over the next peak", res["ratio"], 3.0)

    early = D.fine_offset(Ring(burst), Ring(np.pad(burst, (37, FS))), 0, 0, 0, len(burst),
                          coarse=0, window=FS // 4, guard=24)
    check("burst immediately after reopening (frames)", early["delta"], 37, 0.05)
    silence = D.correlate(burst, np.zeros_like(burst), -50, 50, 10)
    check("silent return has no dominant peak", silence["ratio"], 0, 0)

    print("coarse offset from stand-in block records")
    # The output plays index p_out at time t_out; the input records index n_in at time t_in.
    p_out, t_out, n_in, t_in = 96_000, 10_000_000_000, 150_000, 10_000_200_000  # times in 100 ns
    o2 = Ring(np.zeros(16), blocks=[(p_out + 4800, p_out, t_out, 480, 0)])
    i2 = Ring(np.zeros(16), blocks=[(n_in, n_in, t_in, 480, 0), (0, 0, t_in, 480, L.BLK_GAP),
                                      (0, 0, t_in, 480, L.BLK_TIMESTAMP_ERROR)])
    expected = n_in + (t_out - t_in) * 1e-7 * FS - p_out
    check("coarse offset (frames)", D.coarse_offset(o2, i2, FS), expected, 1e-6)
    jitter = Ring(np.zeros(16), blocks=[(n_in + k, 0, t_in, 480, 0) for k in (-1, 0, 120)])
    check("timestamp outlier on the last packet", D.coarse_offset(o2, jitter, FS), expected, 1e-6)
    o3 = Ring(np.zeros(16), blocks=[(0, 0, 0, 480, L.BLK_GAP)])
    check("no usable output record gives no coarse offset (1 = none)", float(D.coarse_offset(o3, i2, FS) is None),
          1.0, 0)

    print("a peak outside the window")
    coarse_off = 4900.0 + 0.4 * FS  # 0.4 s from the true offset: outside a 0.25 s window, inside 1 s
    res = D.fine_offset(o, i, 0, 0, start, len(burst), coarse=coarse_off, window=int(0.25 * FS), guard=24)
    refused = res["at_edge"] or res["ratio"] < 3.0
    print(f"  within 0.25 s: peak ratio {res['ratio']:.2f}, at the edge {res['at_edge']}")
    check("not accepted within 0.25 s (1 = refused: at the edge or ratio below 3)", float(refused), 1.0, 0)
    res = D.fine_offset(o, i, 0, 0, start, len(burst), coarse=coarse_off, window=FS, guard=24)
    check("found within 1 s (frames)", res["delta"], true_delta, 0.05)

    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
