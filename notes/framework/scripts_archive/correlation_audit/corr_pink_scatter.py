"""Plan Section 149.6: how far one reading of the generator's pink noise's autocorrelation lies from the noise's own
correlation, with the records taken as they are (the default since Section 149.6), against the number of records
averaged: 1 (the page's default average, the latest record), 32 and 320 records of N = 8192 frames at 48 kHz (0.17 s,
5.5 s and 55 s of noise), by the circular estimator. For each count, RUNS independent runs of the simulated generator
(corr_pink_options.py's voss, through the stand-in low-pass of Section 149.2); the mean and the standard deviation over
the runs at four lags, beside the noise's own coefficient. Each run is generated and averaged on its own, so that the
memory stays at one run's samples.

Run:  python corr_pink_scatter.py
"""
import numpy as np
from scipy import signal

from corr_negative_model import FS
from corr_pink_model import filter_taps
from corr_pink_options import LAGS, hann, voss, voss_R

N = 8192
RUNS = 20
SEED = 1496


def one_run(x, k):
    w = hann(N)
    acc = np.zeros(N // 2 + 1)
    e = 0.0
    for r in x[: k * N].reshape(k, N):
        v = r * w  # the records as they are
        acc += np.abs(np.fft.rfft(v)) ** 2
        e += np.sum(v * v)
    out = np.fft.irfft(acc, N)[: N // 4 + 1] / e
    wc = np.fft.irfft(np.abs(np.fft.rfft(w)) ** 2, N)
    return (out / (wc[: N // 4 + 1] / wc[0]))[list(LAGS)]


def main():
    L = 2 * N
    R = voss_R(L)
    true = R[L + np.array(LAGS)] / R[L]
    h = filter_taps()
    rng = np.random.default_rng(SEED)
    print(f"the pink noise's autocorrelation, circular, N = {N}, records as they are; {RUNS} runs for each count")
    print(f"{'':28s}" + "".join(f"{'lag ' + str(t) + f' ({1e3 * t / FS:.2f} ms)':>24s}" for t in LAGS))
    print(f"{'the noise own correlation':28s}" + "".join(f"{v:24.4f}" for v in true))
    for k in (1, 32, 320):
        vals = []
        for _ in range(RUNS):
            x = signal.lfilter(h, 1.0, voss(k * N + 300, rng))[254:254 + k * N]
            vals.append(one_run(x, k))
        vals = np.array(vals)
        name = f"{k} record{'s' if k > 1 else ''} ({k * N / FS:.1f} s)"
        print(f"{name:28s}" + "".join(f"{m:+12.4f} +- {s:7.4f}" for m, s in zip(vals.mean(0), vals.std(0, ddof=1))))


if __name__ == "__main__":
    main()
