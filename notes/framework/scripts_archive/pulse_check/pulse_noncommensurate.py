"""Plan Section 126.6: a pulse of one frame whose period is not a whole number of frames, as the engine makes it.

The engine's square (engine/src/generator.cpp, wave_value, blep_sum, blep_r) replicated sample by sample with its own
arithmetic: the 64-bit phase P(n) = phase0 + n step (mod 2^64), step = llround(f / fs 2^64) (nco.h); the falling edge
at the phase D = (uint64) (d 2^64); the naive level 2A(1 - d) or -2A d; and for each edge kind the corrections r(tau)
of every event within 48 frames, tau = a + m period, a = (P - theta) / 2^64 period, r = H - u from tables of 512
points per frame read by cubic Hermite interpolation with the derivative (the engine's blep_init and hermite).

Checked against an independent model: the band-limited pulse train's Fourier series,
x(t) = sum_k c_k G(k f / fs) exp(j 2 pi k f t / fs), c_k = 2A (1 - exp(-j 2 pi k d)) / (j 2 pi k), c_0 = 0, with
G(nu) = integral of h(t) exp(-j 2 pi nu t) dt the kernel's response (t in frames, nu in cycles per frame).

Prints: each period's rising-edge time and the samples around its pulse, at 997 Hz (48.144 frames a period) and at
1000 Hz (48 frames); the largest difference from the Fourier series; the spectrum's largest component away from the
harmonics, for the band-limited pulse and for the naive pulse (the level alone, edges on the sample grid). With
--json <path> it writes the numbers for fig_pulse_noncommensurate.py.
"""
import json
import math
import sys

import numpy as np
from scipy.signal.windows import kaiser

FS, A, W = 48000.0, 0.5, 1.0          # rate, level, pulse width in frames
KFC, BETA, KZ, KO = 0.45, 14.5, 48, 512
TWO64 = 2.0 ** 64


def kernel(t):
    x = 2 * KFC * t
    arg = np.clip(1 - (t / KZ) ** 2, 0, None)
    return np.where(np.abs(t) < KZ, 2 * KFC * np.sinc(x) * np.i0(BETA * np.sqrt(arg)) / np.i0(BETA), 0.0)


def tables():  # the engine's blep_init: h at KO points a frame, H by 4-point Gauss-Legendre, both scaled to unit area
    d = 1.0 / KO
    tt = -KZ + np.arange(2 * KZ * KO + 1) * d
    h = kernel(tt)
    gx = np.array([-0.8611363115940526, -0.3399810435848563, 0.3399810435848563, 0.8611363115940526])
    gw = np.array([0.3478548451374538, 0.6521451548625461, 0.6521451548625461, 0.3478548451374538])
    mid = -KZ + (np.arange(1, len(tt)) - 0.5) * d
    acc = sum(gw[g] * kernel(mid + 0.5 * d * gx[g]) for g in range(4))
    H = np.concatenate([[0.0], np.cumsum(0.5 * d * acc)])
    area = H[-1]
    return h / area, H / area


h_tab, H_tab = tables()


def blep_r(t):  # the engine's blep_r: cubic Hermite of H with derivative h, less the unit step
    t = np.asarray(t, float)
    inside = (t > -KZ) & (t < KZ)
    x = (np.clip(t, -KZ, KZ) + KZ) * KO
    j = np.minimum(x.astype(np.int64), len(H_tab) - 2)
    u = x - j
    d = 1.0 / KO
    u2, u3 = u * u, u * u * u
    Hv = ((2 * u3 - 3 * u2 + 1) * H_tab[j] + (u3 - 2 * u2 + u) * d * h_tab[j] + (-2 * u3 + 3 * u2) * H_tab[j + 1]
          + (u3 - u2) * d * h_tab[j + 1])
    return np.where(inside, Hv - (t >= 0), 0.0)


def engine_pulse(f, n, phase0=0):
    """The engine's square of duty W f / fs at the frames n (numpy int64), in double, before the float32 output."""
    step = np.uint64(int(round(f / FS * TWO64)))
    d = W * f / FS
    D = np.uint64(int(d * TWO64))
    period = 1.0 / (float(step) / TWO64)
    with np.errstate(over="ignore"):
        P = np.uint64(phase0) + n.astype(np.uint64) * step       # wraps modulo 2^64 as the engine's uint64 does
    v = np.where(P < D, 2 * A * (1 - d), -2 * A * d)
    for theta, sign in ((np.uint64(0), 1.0), (D, -1.0)):
        with np.errstate(over="ignore"):
            a = (P - theta).astype(np.float64) / TWO64 * period   # frames since the latest event of this kind
        tot = np.zeros_like(a)
        m = 0
        while True:  # the engine's two loops: tau = a, a + period, ... < kZ; a - period, ... > -kZ
            t1, t2 = a + m * period, a - (m + 1) * period
            if np.all(t1 >= KZ) and np.all(t2 <= -KZ):
                break
            tot += blep_r(t1) + blep_r(t2)
            m += 1
        v = v + sign * 2 * A * tot
    return v, period, d, int(step)


def kernel_response(nu):  # G(nu) = integral h(t) cos(2 pi nu t) dt (h even), on a fine grid
    t = np.linspace(-KZ, KZ, 2 * KZ * 2048 + 1)
    hk = kernel(t)
    hk /= np.trapezoid(hk, t)
    return np.array([np.trapezoid(hk * np.cos(2 * np.pi * v * t), t) for v in nu])


def fourier_pulse(f_true, d, n, kmax):
    k = np.arange(1, kmax + 1)
    nu = k * f_true / FS
    G = kernel_response(nu)
    c = 2 * A * (1 - np.exp(-2j * np.pi * k * d)) / (2j * np.pi * k)
    ph = np.exp(2j * np.pi * np.outer(n, nu))
    return 2 * np.real(ph @ (c * G))


def main():
    out = {}
    for f in (997.0, 1000.0):
        n = np.arange(0, 12 * 50)
        x, period, d, step = engine_pulse(f, n)
        f_true = step / TWO64 * FS
        rows = []
        for p in range(12):
            te = p * period                       # the rising edge of period p, frames (phase0 = 0)
            k0 = int(math.floor(te))
            idx = np.arange(k0 - 1, k0 + 3)
            idx = idx[(idx >= 0) & (idx < len(x))]
            rows.append({"period": p, "edge": te, "frac": te - k0, "samples": [float(x[i]) for i in idx],
                         "first": int(idx[0]), "max": float(x[max(k0 - 2, 0):k0 + 4].max())})
        out[str(int(f))] = {"period": period, "d": d, "step": step, "f_true": f_true, "rows": rows,
                            "x": x.tolist()}
        print(f"f = {f:g} Hz: period {period:.6f} frames, duty {d:.6e}, step {step}, frequency played "
              f"{f_true:.12f} Hz")
        for r in rows[:6]:
            print(f"  period {r['period']}: rising edge at {r['edge']:10.4f} frames (fraction {r['frac']:.4f}); "
                  f"samples from {r['first']}: " + " ".join(f"{v:+.4f}" for v in r["samples"]) +
                  f"; largest {r['max']:+.4f}")
    # the independent check: the engine's samples against the Fourier series of the band-limited pulse train
    n = np.arange(0, 4000)
    x, period, d, step = engine_pulse(997.0, n)
    f_true = step / TWO64 * FS
    kmax = int(1.0 / (f_true / FS)) + 1          # every harmonic up to nu = 1, where G is long negligible
    xf = fourier_pulse(f_true, d, n, kmax)
    err = float(np.max(np.abs(x - xf)))
    out["fourier_max_diff"] = err
    print(f"997 Hz, 4000 frames: largest difference from the Fourier series {err:.3e} "
          f"(the pulse's peak {float(np.max(x)):.4f})")
    # spectra: the band-limited pulse and the naive one, Kaiser window beta 38, 2^18 frames
    N = 2 ** 18
    n = np.arange(N)
    x, period, d, step = engine_pulse(997.0, n)
    f_true = step / TWO64 * FS
    step_u, D_u = np.uint64(step), np.uint64(int(d * TWO64))
    with np.errstate(over="ignore"):
        P = n.astype(np.uint64) * step_u
    naive = np.where(P < D_u, 2 * A * (1 - d), -2 * A * d)
    win = kaiser(N, 38.0)
    freqs = np.arange(N // 2 + 1) * FS / N
    spec = {}
    for name, sig in (("band-limited", x), ("naive", naive)):
        S = np.abs(np.fft.rfft(sig * win))
        ref = S[np.argmin(np.abs(freqs - f_true))]
        db = 20 * np.log10(np.maximum(S / ref, 1e-30))
        harm = np.zeros(len(freqs), bool)
        for k in range(1, int(0.5 * FS / f_true) + 1):     # the harmonics below fs / 2 and their main lobes
            harm |= np.abs(freqs - k * f_true) <= 40 * FS / N
        harm |= freqs <= 40 * FS / N                       # and DC's
        worst = int(np.argmax(np.where(harm, -1e9, db)))
        spec[name] = {"db": db[::16].tolist(), "worst_db": float(db[worst]), "worst_hz": float(freqs[worst])}
        print(f"  {name:12s}: largest component away from the harmonics {db[worst]:7.1f} dB re the fundamental, at "
              f"{freqs[worst]:9.1f} Hz")
    out["spectrum"] = {"freqs": freqs[::16].tolist(), **spec}
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        with open(sys.argv[2], "w", encoding="utf-8") as fh:
            json.dump(out, fh)
        print("numbers written to", sys.argv[2])


if __name__ == "__main__":
    main()
