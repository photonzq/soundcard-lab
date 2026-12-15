"""Exploration of the balanced-leg lock-in record: segment drifts, the phase line, the break near 3350 s."""
import sys
import numpy as np
from scipy.signal import welch

path = sys.argv[1]
d = np.loadtxt(path, delimiter=",", comments="#", skiprows=4)
t, x1, y1, x2, y2 = d.T
r1, r2 = np.hypot(x1, y1), np.hypot(x2, y2)
th1, th2 = np.arctan2(y1, x1), np.arctan2(y2, x2)
l1, l2 = r1 / r1.mean() - 1, r2 / r2.mean() - 1
tr = t - t[0]
print("segment drifts (ppm/h) and phase drifts (nrad/min), 600 s blocks")
for k in range(0, int(tr[-1]) // 600 + 1):
    s = (tr >= 600 * k) & (tr < 600 * (k + 1))
    if s.sum() < 100:
        continue
    b = [np.polyfit(tr[s], v[s], 1)[0] for v in (l1, l2, l1 - l2, th1, th2)]
    print(f"  {600*k:5d}-{600*(k+1):5d} s: L1 {b[0]*3600e6:+7.0f} L2 {b[1]*3600e6:+7.0f} ratio {b[2]*3600e6:+7.0f}"
          f"  ph1 {b[3]*60e9:+6.1f} ph2 {b[4]*60e9:+6.1f}")
series = {"phase 1": th1, "phase 2": th2, "phase 1-2": th1 - th2, "level 1": l1, "level 2": l2, "ratio": l1 - l2}
for k, v in series.items():
    f, p = welch(v, fs=10, nperseg=16384, window="hann", detrend="linear")
    band = (f >= 0.004) & (f <= 0.05)
    i = np.argsort(p[band])[::-1][:3]
    print(f"{k}: top lines 4-50 mHz: " + ", ".join(f"{f[band][j]*1e3:.2f} mHz ({1/f[band][j]:.0f} s) x{p[band][j]/np.median(p[band]):.0f}" for j in i))
# finer spectrum of phase 1 around the line
for k in ("phase 1", "phase 2", "phase 1-2"):
    f, p = welch(series[k], fs=10, nperseg=32768, window="hann", detrend="linear")
    band = (f >= 0.004) & (f <= 0.05)
    j = np.argmax(p[band])
    print(f"{k} (32768 frames): peak {f[band][j]*1e3:.3f} mHz, x{p[band][j]/np.median(p[band]):.0f}")
# least squares sinusoid + smooth drift, frequency grid
u = 2 * (t - t[0]) / (t[-1] - t[0]) - 1
for deg in (9, 15):
    drift = np.polynomial.legendre.legvander(u, deg)
    def fit(v, f):
        a = np.column_stack([np.cos(2*np.pi*f*t), np.sin(2*np.pi*f*t), drift])
        c, *_ = np.linalg.lstsq(a, v, rcond=None)
        res = v - a @ c
        return np.hypot(c[0], c[1]), np.degrees(np.arctan2(-c[1], c[0])), res.std()
    grid = np.linspace(0.006, 0.020, 1401)
    best = max(grid, key=lambda f: fit(th1 - th2, f)[0])
    print(f"deg {deg}: best frequency on the phase difference {best*1e3:.3f} mHz (period {1/best:.1f} s)")
    for k, v in series.items():
        a, ph, rs = fit(v, best)
        unit = 1e9
        print(f"   {k}: amplitude {a*unit:.1f} n(rad or 1e-9), phase {ph:+.0f} deg, residual rms {rs*unit:.0f}")
# when did the break happen: the stream time and the clock time if the file name is the save time
i = np.argmin(np.abs(tr - 3350))
print("t at 3350 s of the record:", t[i])
