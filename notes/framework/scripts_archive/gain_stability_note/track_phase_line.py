"""Track the phase line of input 1 over the record: in blocks of 1200 s (step 300 s), the frequency and amplitude of
the largest sinusoid between 5 and 20 mHz in the phase (each block detrended with a cubic), by a least-squares scan."""
import sys
import numpy as np

d = np.loadtxt(sys.argv[1], delimiter=",", comments="#", skiprows=4)
t, x1, y1, x2, y2 = d.T
tr = t - t[0]
th1, th2 = np.arctan2(y1, x1), np.arctan2(y2, x2)
r1 = np.hypot(x1, y1)
l1 = r1 / r1.mean() - 1
grid = np.linspace(0.005, 0.020, 601)


def scan(tt, v):
    u = (tt - tt.mean()) / (tt[-1] - tt[0])
    base = np.column_stack([u ** k for k in range(4)])
    best = (0, 0, 0)
    for f in grid:
        a = np.column_stack([np.cos(2 * np.pi * f * tt), np.sin(2 * np.pi * f * tt), base])
        c, *_ = np.linalg.lstsq(a, v, rcond=None)
        amp = np.hypot(c[0], c[1])
        if amp > best[1]:
            best = (f, amp, np.degrees(np.arctan2(-c[1], c[0])))
    return best


for s0 in range(0, int(tr[-1]) - 1199, 300):
    sel = (tr >= s0) & (tr < s0 + 1200)
    f1, a1, _ = scan(tr[sel], th1[sel])
    f2, a2, _ = scan(tr[sel], th2[sel])
    fl, al, _ = scan(tr[sel], l1[sel])
    print(f"{s0:5d}-{s0+1200:5d} s: phase 1 {f1*1e3:6.2f} mHz ({1/f1:5.0f} s) {a1*1e9:5.0f} nrad | phase 2 {f2*1e3:6.2f} mHz "
          f"{a2*1e9:4.0f} nrad | level 1 {fl*1e3:6.2f} mHz {al*1e9:5.0f} ppb")
