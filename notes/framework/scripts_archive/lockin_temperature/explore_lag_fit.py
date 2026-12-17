"""Fit v = a + b t + c T_tau, with T_tau the temperature through a first-order lag tau, for each quantity.

The second exploration of the record of gain_stability.md, Section 8: the model that ../lockin_temperature.py then
took over (its Eq. 18), here on a coarse grid of tau (0 to 180 min, 12 values) and with the ratio as R2/R1, the clock's
end time written in. Kept as run; the note's numbers come from ../lockin_temperature.py.

    python explore_lag_fit.py lockin_stream-20261216-211428.csv EB4266100093-0000001.csv
    (from research_records/lockin_stability/local/, where the two records are kept)
"""
import datetime as dt
import sys

import numpy as np

lock, temp = sys.argv[1], sys.argv[2]
d = np.loadtxt(lock, delimiter=",", comments="#", skiprows=4)
t, x1, y1, x2, y2 = d.T
end = dt.datetime(2026, 12, 16, 21, 14, 28)
r1, r2 = np.hypot(x1, y1), np.hypot(x2, y2)
p1, p2 = np.arctan2(y1, x1), np.arctan2(y2, x2)
rows, on = [], False
for ln in open(temp, encoding="utf-8", errors="replace").read().splitlines():
    if ln.startswith("Date,Time,Temperature"):
        on = True
        continue
    if on and ln.strip():
        a = ln.split(",")
        yy, mm, dd = (int(v) for v in a[0].split("/"))
        h, m, s = (int(v) for v in a[1].split(":"))
        rows.append((dt.datetime(2000 + yy, mm, dd, h, m, s), float(a[2])))
tt = np.array([(r[0] - end).total_seconds() + t[-1] for r in rows])
T = np.array([r[1] for r in rows])
# minute means of the lock-in on the logger's samples
idx = np.searchsorted(t, tt)
def means(v):
    out = np.full(len(tt), np.nan)
    for i, c in enumerate(tt):
        lo, hi = np.searchsorted(t, c - 30), np.searchsorted(t, c + 30)
        if hi - lo > 500:
            out[i] = v[lo:hi].mean()
    return out
q = {"R1 ppm": (means(r1) / r1.mean() - 1) * 1e6, "R2 ppm": (means(r2) / r2.mean() - 1) * 1e6,
     "ratio ppm": (means(r2 / r1) / (r2 / r1).mean() - 1) * 1e6,
     "p1 urad": (means(p1) - p1.mean()) * 1e6, "p2 urad": (means(p2) - p2.mean()) * 1e6}
ok = np.isfinite(q["R1 ppm"])
dtm = 60.0
def lag(T, tau_min):
    if tau_min <= 0:
        return T.copy()
    a = np.exp(-1.0 / tau_min)
    out = np.empty_like(T)
    out[0] = T[0]
    for i in range(1, len(T)):
        out[i] = a * out[i - 1] + (1 - a) * T[i]
    return out
for name, v in q.items():
    best = None
    for tau in [0, 2, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180]:
        Tl = lag(T, tau)
        A = np.column_stack([np.ones(ok.sum()), (tt[ok] - tt[ok].mean()) / 3600, Tl[ok] - Tl[ok].mean()])
        coef, res, *_ = np.linalg.lstsq(A, v[ok], rcond=None)
        rms = np.sqrt(np.mean((v[ok] - A @ coef) ** 2))
        if best is None or rms < best[0]:
            best = (rms, tau, coef)
    A0 = np.column_stack([np.ones(ok.sum()), (tt[ok] - tt[ok].mean()) / 3600])
    c0 = np.linalg.lstsq(A0, v[ok], rcond=None)[0]
    rms0 = np.sqrt(np.mean((v[ok] - A0 @ c0) ** 2))
    print(f"{name}: drift only rms {rms0:.1f}; best tau {best[1]} min rms {best[0]:.1f}, drift {best[2][1]:+.1f}/h, "
          f"temp coef {best[2][2]:+.2f}/K")
