"""The slow periodic phase line of the E2x2 lock-in record at 192 kHz (framework_plan.md, Section 67): the largest line
of each phase's and level's spectrum between 4 and 50 mHz (Welch, Hann, 16384 frames of 0.1 s, linear detrend), then a
least-squares sinusoid at the phases' line frequency, refined over +-0.5 mHz, fitted to each phase (rad), each
relative level and the phase difference together with a smooth drift (Legendre polynomials up to degree 9 over the
record, which take the levels' warm-up curve that a straight line leaves in). A small additive signal at a neighbouring
frequency would modulate the relative level and the phase (rad) by the same amplitude; a delay or clock modulation
would move the phase alone.

    python phase_line_fit.py <the lock-in CSV>"""
import sys

import numpy as np
from scipy.signal import welch


def fit(t, v, f):
    """Amplitude and phase of a sinusoid at f (Hz) with a smooth drift, by least squares; and the rms residual."""
    u = 2 * (t - t[0]) / (t[-1] - t[0]) - 1
    drift = np.polynomial.legendre.legvander(u, 9)
    a = np.column_stack([np.cos(2 * np.pi * f * t), np.sin(2 * np.pi * f * t), drift])
    c, *_ = np.linalg.lstsq(a, v, rcond=None)
    res = v - a @ c
    return float(np.hypot(c[0], c[1])), float(np.arctan2(-c[1], c[0])), float(res.std())


def main():
    data = np.loadtxt(sys.argv[1], delimiter=",", comments="#", skiprows=4)
    t, x1, y1, x2, y2 = data.T
    th1, th2 = np.arctan2(y1, x1), np.arctan2(y2, x2)
    r1, r2 = np.hypot(x1, y1), np.hypot(x2, y2)
    series = {"phase 1 (rad)": th1, "phase 2 (rad)": th2, "phase 1 - 2 (rad)": th1 - th2,
              "level 1 (relative)": r1 / r1.mean() - 1, "level 2 (relative)": r2 / r2.mean() - 1}
    for k, v in series.items():
        f, p = welch(v, fs=10, nperseg=16384, window="hann", detrend="linear")
        band = (f >= 0.004) & (f <= 0.05)
        i = int(np.argmax(p[band]))
        print(f"{k}: largest line between 4 and 50 mHz at {f[band][i] * 1e3:.2f} mHz (period {1 / f[band][i]:.0f} s), "
              f"{p[band][i] / np.median(p[band]):.0f} times the band's median")
    # the line frequency refined on the phase difference, where it stands out most
    grid = np.linspace(8.04e-3, 9.04e-3, 201)
    amps = [fit(t, th1 - th2, f)[0] for f in grid]
    f0 = float(grid[int(np.argmax(amps))])
    print(f"\nline frequency from the phase difference: {f0 * 1e3:.3f} mHz, period {1 / f0:.1f} s")
    for k, v in series.items():
        amp, ph, rr = fit(t, v, f0)
        unit = "nrad" if "phase" in k else "ppb"
        print(f"  {k}: amplitude {amp * 1e9:.0f} {unit}, phase of the sinusoid {np.degrees(ph):+.0f} deg, rms "
              f"residual {rr * 1e9:.0f} {unit}")


if __name__ == "__main__":
    main()
