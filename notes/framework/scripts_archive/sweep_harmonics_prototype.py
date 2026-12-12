"""Prototype of the harmonic levels read from a synchronised exponential sweep (framework_plan.md, Section 43), in numpy,
before the gateway's C++ (gateway/src/sweep_harmonics.cpp). It plays the engine's synchronised sweep (gen_sweep_frames,
gen_sweep_phase: phi(t) = 2 pi f1 L (exp(t/L) - 1) with f1 L whole, 20 ms raised-cosine fades) through a memoryless
polynomial P(x) = x + a2 x^2 + a3 x^3 + a4 x^4 + a5 x^5 (each harmonic synthesised at the sweep's amplitude and faded
out below half the sample rate, as a converter passes them), deconvolves the response by the engine's regularised division
(fra_sweep_deconvolve: Y conj(X) / (|X|^2 + eps), eps = 1e-8 max|X|^2 in the band and max|X|^2 outside), cuts out
each harmonic's response at L ln k ahead of the linear one with the window rules of Section 43, and compares the
levels against frequency with the exact ones of the polynomial, the harmonics of P(A sin theta) from a fine FFT over
one period.

It prints, per harmonic, the largest difference from the exact level over the middle of its range, and with --save
writes the deconvolved response and the windows to an .npz for the section's figure (fig_sweep_harmonics.py).

    python sweep_harmonics_prototype.py [--seconds 2] [--rate 48000] [--save FILE]"""
import argparse

import numpy as np

K = 5  # harmonics 2 .. K
A = 0.5  # the sweep's amplitude (FS)
POLY = {1: 1.0, 2: 0.02, 3: 0.04, 4: 0.01, 5: 0.02}  # P(x) = sum a_n x^n
F1, F2 = 20.0, 20000.0
POINTS_PER_OCTAVE = 24
FADE_S = 0.02  # the sweep's raised-cosine fades at both ends (the engine's FRA, prepare_sweep)


def sweep(seconds, fs):
    """The sweep (amplitude A, the fades included), its phase phi(n), its envelope a(n) = A e(n), its instantaneous
    frequency f(n) and L."""
    lr = np.log(F2 / F1)
    cycles = max(1.0, round(F1 * seconds / lr))
    L = cycles / F1
    n = int(round(L * lr * fs))
    t = np.arange(n) / fs
    phi = 2 * np.pi * F1 * L * np.expm1(t / L)
    fade = int(round(0.02 * fs))
    e = np.ones(n)
    r = np.arange(fade)
    e[:fade] = 0.5 - 0.5 * np.cos(np.pi * r / fade)
    e[n - fade:] = 0.5 - 0.5 * np.cos(np.pi * (fade - r) / fade)
    return A * e * np.sin(phi), phi, A * e, F1 * np.exp(t / L), L


def poly(x):
    return sum(a * x ** p for p, a in POLY.items())


def harmonic_coefficients(a):
    """D_k(a), k = 0 .. 7: P(a sin theta) = Re D_0 + sum_k 2 Re(D_k exp(i k theta)), for every amplitude in `a`."""
    th = 2 * np.pi * np.arange(64) / 64
    out = np.zeros((len(a), 8), complex)
    for p, coef in POLY.items():
        c = np.fft.rfft(np.sin(th) ** p)[:8] / 64  # sin^p theta = Re c_0 + sum 2 Re(c_k exp(i k theta))
        out += coef * np.outer(a ** p, c)
    return out


def device(phi, a, f, fs):
    """The polynomial's output with the harmonics as a converter passes them: each harmonic k of the sweep synthesised
    from its coefficient at the sweep's amplitude, and faded out by a raised cosine while k f passes from 0.40 fs to
    0.45 fs, so that nothing folds back from above half the sample rate (a polynomial applied to the samples would
    fold its harmonics back into the band)."""
    d = harmonic_coefficients(a)
    y = np.zeros(len(phi))
    for k in range(1, 8):
        u = np.clip((k * f / fs - 0.40) / 0.05, 0.0, 1.0)
        g = 0.5 + 0.5 * np.cos(np.pi * u)
        y += 2 * np.real(d[:, k] * np.exp(1j * k * phi)) * g
    return y


def exact_hd():
    """|c_k| / |c_1| of P(A sin theta), k = 2 .. K, from a fine FFT over one period."""
    th = 2 * np.pi * np.arange(4096) / 4096
    c = np.abs(np.fft.rfft(poly(A * np.sin(th))))
    return {k: c[k] / c[1] for k in range(2, K + 1)}


def deconvolve(x, y, fs, delay):
    before = int(round(0.1 * fs))
    tail = int(round(0.5 * fs))
    record = before + len(x) + tail + delay
    nfft = 1
    while nfft < 2 * record:
        nfft *= 2
    xr = np.zeros(nfft)
    yr = np.zeros(nfft)
    xr[before:before + len(x)] = x
    yr[before + delay:before + delay + len(y)] = y
    X, Y = np.fft.rfft(xr), np.fft.rfft(yr)
    f = np.arange(len(X)) * fs / nfft
    xmax = np.max(np.abs(X) ** 2)
    eps = np.where((f >= F1) & (f <= F2), 1e-8 * xmax, xmax)
    return np.fft.irfft(Y * np.conj(X) / (np.abs(X) ** 2 + eps), nfft)


def windows(L, fs):
    """The window of every response, k = 1 .. K: from t_k - p to t_k + w around t_k = -L ln k, w = 0.8 L ln(K/(K-1))
    (the smallest gap, between harmonics K and K - 1, less a fifth), p = w / 5, half-Hann tapers of p at both ends."""
    w = 0.8 * L * np.log(K / (K - 1))
    p = w / 5
    return w, p


def band_power(spec, f_axis, centre):
    """The mean of |H|^2 over the 1/24-octave band around `centre`, or the value interpolated at the centre where the
    band holds fewer than two bins."""
    lo, hi = centre * 2 ** (-0.5 / POINTS_PER_OCTAVE), centre * 2 ** (0.5 / POINTS_PER_OCTAVE)
    sel = (f_axis >= lo) & (f_axis <= hi)
    if np.count_nonzero(sel) >= 2:
        return float(np.mean(spec[sel]))
    return float(np.interp(centre, f_axis, spec))


def harmonics(ir, fs, L, peak):
    """HD_k(f) on a grid of 24 points per octave, k = 2 .. K, from the circular response `ir` with the linear peak at
    index `peak`."""
    nfft_ir = len(ir)
    w, p = windows(L, fs)
    nw, np_ = int(round(w * fs)), int(round(p * fs))
    n = np_ + nw
    nfft = 1
    while nfft < max(2 * n, fs // 2):
        nfft *= 2
    taper = np.ones(n)
    r = np.arange(np_)
    ramp = 0.5 - 0.5 * np.cos(np.pi * (r + 0.5) / np_)
    taper[:np_] = ramp
    taper[n - np_:] = ramp[::-1]
    f_axis = np.arange(nfft // 2 + 1) * fs / nfft
    spectra = {}
    for k in range(1, K + 1):
        centre = peak - int(round(L * np.log(k) * fs))
        idx = (centre - np_ + np.arange(n)) % nfft_ir
        seg = ir[idx] * taper
        spectra[k] = np.abs(np.fft.rfft(seg, nfft)) ** 2
    octaves = np.log2(F2 / F1)
    grid = F1 * 2 ** (np.arange(int(np.floor(octaves * POINTS_PER_OCTAVE)) + 1) / POINTS_PER_OCTAVE)
    # Where a level holds: the fundamental past the sweep's fade-in and five resolutions of the window above f1 (the
    # response's edge there), and the harmonic before the fade-out (where the reference it is divided by is faded).
    f_lo = max(F1 * np.exp(FADE_S / L), F1 + 5.0 / (w + p))
    out = {}
    for k in range(2, K + 1):
        f_hi = F2 * np.exp(-FADE_S / L) / k
        hd = np.full(len(grid), np.nan)
        for i, f in enumerate(grid):
            if f_lo <= f <= f_hi:
                hd[i] = np.sqrt(band_power(spectra[k], f_axis, k * f) / band_power(spectra[1], f_axis, f))
        out[k] = hd
    return grid, out, w, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=2.0)
    ap.add_argument("--rate", type=int, default=48000)
    ap.add_argument("--delay", type=int, default=1234, help="the path's delay (frames)")
    ap.add_argument("--save", default=None)
    args = ap.parse_args()
    fs = args.rate
    x, phi, amp, finst, L = sweep(args.seconds, fs)
    y = device(phi, amp, finst, fs)
    ir = deconvolve(x, y, fs, args.delay)
    peak = int(np.argmax(np.abs(ir)))
    grid, hd, w, p = harmonics(ir, fs, L, peak)
    ex = exact_hd()
    print(f"L = {L:.4f} s, sweep {len(x) / fs:.4f} s, linear peak at frame {peak} (delay {args.delay}), "
          f"window w = {w * 1e3:.1f} ms after t_k and p = {p * 1e3:.1f} ms before")
    for k in range(2, K + 1):
        # over the harmonic's whole range, less where the model device fades the harmonic out (k f above 0.40 fs)
        sel = np.isfinite(hd[k]) & (k * grid <= 0.40 * fs)
        err = 20 * np.log10(hd[k][sel] / ex[k])
        g = grid[sel]
        print(f"  harmonic {k}: at {-L * np.log(k) * 1e3:.1f} ms; exact {20 * np.log10(ex[k]):.3f} dBc; "
              f"{np.count_nonzero(sel)} points from {g[0]:.1f} to {g[-1]:.1f} Hz, error {err.min():+.4f} to "
              f"{err.max():+.4f} dB")
    if args.save:
        np.savez_compressed(args.save, ir=ir, fs=fs, L=L, peak=peak, w=w, p=p, grid=grid,
                            hd=np.array([hd[k] for k in range(2, K + 1)]), exact=np.array([ex[k] for k in range(2, K + 1)]))
        print("saved", args.save)


if __name__ == "__main__":
    main()
