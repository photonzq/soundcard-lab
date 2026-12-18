"""Numbers of framework_plan.md, Section 91: why the main page's correlation goes wrong towards the edges of its lags,
window by window. For each of the engine's windows (engine/src/spectrum.cpp, window_fill_d: periodic cosine sums
w[n] = a0 - a1 cos x + a2 cos 2x - ..., x = 2 pi n / N, the coefficients copied below with their sources' names) and a
record of N = 8192 frames, at the lag tau = f N / 4 for f = 0.7 (the limit) and f = 1 (the row's edge):

- c_w(tau) = sum_n w[n] w[(n + tau) mod N] / sum_n w[n]^2, the window's circular correlation the engine divides by
  (welch_correlation; clipped at 0.001 there);
- h(tau) = sum_{n < N - tau} w[n] w[n + tau] / sum_n w[n] w[(n + tau) mod N], the height a true delay of tau frames
  reads in the plain form: the samples of a frame that wrap round carry no common signal, so only the linear overlap
  counts in the numerator, while the engine divides by the circular one;
- G(tau) = [sqrt(sum_n w[n]^2 w[(n+tau) mod N]^2) / sum_n w[n] w[(n+tau) mod N]] / [sqrt(sum w^4) / sum w^2], the
  noise of the plain form at lag tau for two unrelated white signals, over its noise at lag 0;
- h / G, a true delay's peak over the noise at its lag, relative to the same at lag 0;
- the engine's own reading, dividing by max(c_w, 0.001) as welch_correlation does: a true delay's height
  h_e = (sum_{n < N - tau} w[n] w[n + tau] / sum w^2) / max(c_w, 0.001), and the noise G_e likewise over lag 0's;
- f_0, the first fraction of N/4 at which c_w falls to 0.001, where the engine's division stops following the window.
Prints a table. Run:  python corr_edge_numbers.py
"""
import numpy as np

N = 8192
WINDOWS = {  # engine/src/spectrum.cpp, window_fill_d
    "rectangular": [1.0],
    "hann": [0.5, 0.5],
    "blackman-harris": [0.35875, 0.48829, 0.14128, 0.01168],
    "flattop": [0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368],
    "blackman-harris-7": [0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                          0.01081174209837, 0.00077658482522, 0.00001388721735],
    "hft90d": [1.0, 1.942604, 1.340318, 0.440811, 0.043097],
    "hft116d": [1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288],
    "hft144d": [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360],
    "albrecht-7": [2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001, 6.578534329560609e-002,
                   1.076186730534183e-002, 7.700127105808265e-004, 1.368088305992921e-005],
}


def window(a):
    x = 2.0 * np.pi * np.arange(N) / N
    return sum(((-1) ** k) * a[k] * np.cos(k * x) for k in range(len(a)))


def numbers(w, tau):
    ws = np.roll(w, -tau)                      # w[(n + tau) mod N]
    s2 = float(np.sum(w * w))
    circ = float(np.sum(w * ws))
    lin = float(np.sum(w[:N - tau] * w[tau:]))
    cw = circ / s2
    h = lin / circ
    noise0 = np.sqrt(np.sum(w ** 4)) / s2
    g = float(np.sqrt(np.sum(w ** 2 * ws ** 2)) / circ / noise0)
    div = max(cw, 1e-3)                        # welch_correlation's clip
    h_e = lin / s2 / div
    g_e = float(np.sqrt(np.sum(w ** 2 * ws ** 2)) / s2 / div / noise0)
    return cw, h, g, h_e, g_e


def first_clip(w):
    """The first fraction of N/4 at which c_w <= 0.001, or None."""
    spec = np.fft.rfft(w)
    cw = np.fft.irfft(np.abs(spec) ** 2, N)
    cw = cw / cw[0]
    below = np.nonzero(cw[:N // 4 + 1] <= 1e-3)[0]
    return below[0] / (N / 4) if below.size else None


print(f"N = {N}; lags tau = f N/4: f = 0.7 is {int(0.7 * N / 4)} frames ({0.7 * N / 4 / 48000 * 1e3:.2f} ms at 48 kHz),"
      f" f = 1 is {N // 4} frames ({N / 4 / 48000 * 1e3:.2f} ms)")
print(f"{'window':18s} | {'c_w 0.7':>8s} {'c_w 1.0':>8s} | {'h_e 0.7':>7s} {'h_e 1.0':>8s} | {'G_e 0.7':>7s}"
      f" {'G_e 1.0':>8s} | {'h/G 0.7':>7s} | {'f_0':>5s}")
for name, a in WINDOWS.items():
    w = window(a)
    r07 = numbers(w, int(0.7 * N / 4))
    r10 = numbers(w, N // 4)
    f0 = first_clip(w)
    print(f"{name:18s} | {r07[0]:8.4f} {r10[0]:8.4f} | {r07[3]:7.3f} {r10[3]:8.2f} | {r07[4]:7.2f} {r10[4]:8.1f} |"
          f" {r07[3] / r07[4]:7.3f} | {f0 if f0 is None else round(f0, 3)!s:>5s}")
