"""Short benchmark: how much of one CPU core the analyser's DSP takes in Python.

Data: two channels at 192 kHz (one second = 384 000 samples). Each test runs the
operation several times and reports the fastest run, then the real-time load
(processing time divided by the duration of the data processed). Runs in a few
seconds; no audio device is opened.

Tests
  1. FFT of 2^20 points (numpy.fft.rfft), float64 and float32.
  2. Welch spectrum of 1 s, both channels, 16384-point segments, 50 % overlap.
  3. Pole-zero-corrected trapezoid of 1 s, one channel, vectorised in numpy
     (Jordanov & Knoll recursion written as differences and cumulative sums).
  4. The same trapezoid as a streaming filter: 100 blocks of 10 ms through
     scipy.signal.lfilter with its state carried between blocks.
  5. Lock-in: complex mixing of both channels with a numerically generated
     reference, 4th-order Butterworth low-pass as second-order sections with
     state carried between 100 blocks, decimation to 1 kHz.
  6. Single-frequency DFT (frequency-response point) of 1 s, both channels.
  7. Pulse trigger: threshold crossings of the shaped signal and their maxima.
  8. The trapezoid written as a per-sample loop compiled with numba, if numba is
     installed (compile time excluded).
"""
import platform
import sys
import time

import numpy as np
import scipy
import scipy.signal as sig

sys.stdout.reconfigure(encoding="utf-8")

FS = 192_000
N1 = FS                    # one second
BLOCK = FS // 100          # 10 ms
rng = np.random.default_rng(1)
x2 = rng.standard_normal((2, N1))          # two channels, float64
x1 = x2[0].copy()


def best(fn, repeat=7):
    t = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        t.append(time.perf_counter() - t0)
    return min(t)


def report(name, seconds, data_seconds):
    load = seconds / data_seconds
    print(f"{name:<58s} {seconds * 1e3:9.2f} ms  for {data_seconds:6.3f} s of data"
          f"  -> load {100 * load:7.3f} % of one core")


print("Python", platform.python_version(), "| numpy", np.__version__, "| scipy", scipy.__version__)
print("CPU:", platform.processor(), "|", platform.machine())
print()

# 1. FFT
n_fft = 2 ** 20
xf = rng.standard_normal(n_fft)
xf32 = xf.astype(np.float32)
report("1a rfft 2^20 float64", best(lambda: np.fft.rfft(xf)), n_fft / FS)
report("1b rfft 2^20 float32 (numpy promotes to float64)", best(lambda: np.fft.rfft(xf32)), n_fft / FS)
try:
    import scipy.fft as sfft
    report("1c scipy.fft.rfft 2^20 float32 (stays float32)", best(lambda: sfft.rfft(xf32)), n_fft / FS)
except ImportError:
    pass

# 2. Welch
report("2  welch, 2 ch x 1 s, nperseg 16384, 50 % overlap",
       best(lambda: sig.welch(x2, FS, nperseg=16384, noverlap=8192, axis=-1)), 1.0)

# 3. Trapezoid, vectorised.  k = rise in samples, l = k + flat top, M = decay time
# constant of the preamplifier pulse in samples.  At 192 kHz a 20 us rise is k = 4,
# a 1-sample flat top gives l = 5, and a 50 us decay gives M = 9.6.  The cost of the
# vectorised form does not depend on k or l.
def trapezoid_vec(v, k, l, M):
    d = v.copy()
    d[k:] -= v[:-k]
    d[l:] -= v[:-l]
    d[k + l:] += v[:-(k + l)]
    p = np.cumsum(d)
    r = p + M * d
    return np.cumsum(r)


report("3  trapezoid, vectorised numpy, 1 ch x 1 s",
       best(lambda: trapezoid_vec(x1, 4, 5, 9.6)), 1.0)

# 4. Trapezoid as one IIR filter, streamed in 10 ms blocks
def trapezoid_ba(k, l, M):
    # d(z) = (1 - z^-k)(1 - z^-l); p = d/(1 - z^-1); r = p + M d; s = r/(1 - z^-1)
    dk = np.zeros(k + 1); dk[0] = 1; dk[k] = -1
    dl = np.zeros(l + 1); dl[0] = 1; dl[l] = -1
    d = np.convolve(dk, dl)
    b = np.convolve(d, [1 + M, -M])      # (1 + M - M z^-1) d(z)
    a = np.convolve([1, -1], [1, -1])    # two integrators
    return b, a


b, a = trapezoid_ba(4, 5, 9.6)


def trapezoid_stream():
    zi = np.zeros(max(len(a), len(b)) - 1)
    out = np.empty(N1)
    for i in range(0, N1, BLOCK):
        out[i:i + BLOCK], zi = sig.lfilter(b, a, x1[i:i + BLOCK], zi=zi)
    return out


report("4  trapezoid, lfilter streamed in 100 blocks of 10 ms", best(trapezoid_stream), 1.0)

# Check that the streamed IIR form equals the vectorised form, on an exponential pulse
# v(n) = q^n with q = M/(M+1), for which the pole-zero term cancels exactly and the
# flat top is k (M + 1) = 4 x 10.6 = 42.4 (the pulse starts at n = 20, the flat top
# spans n = 23 to 24).
q = 9.6 / 10.6
v = np.zeros(200); v[20:] = q ** np.arange(180)
s_vec = trapezoid_vec(v, 4, 5, 9.6)
s_iir = sig.lfilter(b, a, v)
print(f"   check: max |vectorised - IIR| on a test pulse = {np.max(np.abs(s_vec - s_iir)):.2e};"
      f" flat top {s_vec[23]:.4f} and {s_vec[24]:.4f}, expected 42.4000;"
      f" output 20 samples after the pulse {s_vec[40]:.1e}, expected 0")

# 5. Lock-in on both channels
f_ref = 1234.5
sos = sig.butter(4, 100, fs=FS, output="sos")
t = np.arange(N1) / FS
ref = np.exp(-2j * np.pi * f_ref * t)
DEC = FS // 1000


def lockin_stream():
    zi = np.zeros((sos.shape[0], 2, 2), dtype=complex)
    outs = []
    for i in range(0, N1, BLOCK):
        mixed = x2[:, i:i + BLOCK] * ref[i:i + BLOCK]
        y, zi = sig.sosfilt(sos, mixed, axis=-1, zi=zi)
        outs.append(y[:, ::DEC])
    return np.concatenate(outs, axis=-1)


report("5  lock-in, 2 ch, mix + 4th-order low-pass + decimate, 100 blocks", best(lockin_stream), 1.0)

# 6. Single-frequency DFT (one FRA point)
report("6  single-bin DFT, 2 ch x 1 s (dot product)", best(lambda: x2 @ ref), 1.0)

# 7. Trigger: threshold crossings and per-pulse maxima
shaped = trapezoid_vec(x1, 4, 5, 9.6)
thr = 4 * np.std(shaped)


def trigger():
    above = shaped > thr
    edges = np.flatnonzero(above[1:] & ~above[:-1]) + 1
    ends = np.flatnonzero(~above[1:] & above[:-1]) + 1
    if len(ends) and len(edges) and ends[0] < edges[0]:
        ends = ends[1:]
    m = min(len(edges), len(ends))
    return np.maximum.reduceat(shaped, np.r_[edges[:m], ends[:m]].reshape(2, -1).T.ravel())[::2] if m else []


report("7  trigger and pulse maxima, 1 ch x 1 s", best(trigger), 1.0)

# 8. numba per-sample loop
try:
    import numba

    @numba.njit(cache=False)
    def trapezoid_loop(v, k, l, M):
        n = v.shape[0]
        out = np.empty(n)
        p = 0.0
        s = 0.0
        for i in range(n):
            d = v[i]
            if i >= k:
                d -= v[i - k]
            if i >= l:
                d -= v[i - l]
            if i >= k + l:
                d += v[i - k - l]
            p += d
            s += p + M * d
            out[i] = s
        return out

    trapezoid_loop(x1[:100], 4, 5, 9.6)        # compile
    report(f"8  trapezoid, numba {numba.__version__} per-sample loop, 1 ch x 1 s",
           best(lambda: trapezoid_loop(x1, 4, 5, 9.6)), 1.0)
    print(f"   check: max |numba - vectorised| = "
          f"{np.max(np.abs(trapezoid_loop(x1, 4, 5, 9.6) - trapezoid_vec(x1, 4, 5, 9.6))):.2e}")
except ImportError:
    print("8  numba not installed")
