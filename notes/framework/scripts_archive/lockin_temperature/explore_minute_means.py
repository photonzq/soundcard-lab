"""Quick look: 1-min means of the lock-in levels and phases against the logger's temperature, and their lag.

The first exploration of the record of gain_stability.md, Section 8, before ../lockin_temperature.py was written: the
ratio here is R2/R1 (the note's is R1/R2), the lag a plain shift of the 5-min mean by -30 to +90 min chosen for the
largest |r| without a drift term, and the clock's end time is written in. Kept as run; its numbers are not the note's.

    python explore_minute_means.py lockin_stream-20261216-211428.csv EB4266100093-0000001.csv
    (from research_records/lockin_stability/local/, where the two records are kept)
"""
import datetime as dt
import json
import sys

import numpy as np

lock, temp = sys.argv[1], sys.argv[2]
lines = open(lock, encoding="utf-8").read().splitlines()[:4]
info = json.loads(lines[2][len("# info:"):])
d = np.loadtxt(lock, delimiter=",", comments="#", skiprows=4)
t, x1, y1, x2, y2 = d.T
end = dt.datetime(2026, 12, 16, 21, 14, 28)
clock = np.array([end - dt.timedelta(seconds=t[-1] - s) for s in t[[0, -1]]])
print("record", clock, "frames", len(t), "gaps", np.sum(np.diff(t) > 0.15))
r1, r2 = np.hypot(x1, y1), np.hypot(x2, y2)
p1, p2 = np.arctan2(y1, x1), np.arctan2(y2, x2)
print("R1 mean", r1.mean(), "R2 mean", r2.mean(), "R1/R2", r1.mean() / r2.mean())
# temperature
rows = []
on = False
for ln in open(temp, encoding="utf-8", errors="replace").read().splitlines():
    if ln.startswith("Date,Time,Temperature"):
        on = True
        continue
    if on and ln.strip():
        a = ln.split(",")
        yy, mm, dd = (int(v) for v in a[0].split("/"))
        h, m, s = (int(v) for v in a[1].split(":"))
        rows.append((dt.datetime(2000 + yy, mm, dd, h, m, s), float(a[2]), float(a[3])))
tt = np.array([(r[0] - end).total_seconds() + t[-1] for r in rows])  # in stream seconds
T = np.array([r[1] for r in rows])
H = np.array([r[2] for r in rows])
# 1-min means of the lock-in centred on each temperature sample
def means(v):
    out = np.full(len(tt), np.nan)
    for i, c in enumerate(tt):
        m = (t >= c - 30) & (t < c + 30)
        if m.sum() > 500:
            out[i] = v[m].mean()
    return out
q = {"R1 ppm": (means(r1) / r1.mean() - 1) * 1e6, "R2 ppm": (means(r2) / r2.mean() - 1) * 1e6,
     "ratio ppm": (means(r2 / r1) / (r2 / r1).mean() - 1) * 1e6,
     "p1 urad": (means(p1) - p1.mean()) * 1e6, "p2 urad": (means(p2) - p2.mean()) * 1e6}
ok = np.isfinite(q["R1 ppm"])
print("overlap samples", ok.sum())
k = 5
Ts = np.convolve(T, np.ones(k) / k, mode="same")
Ts[:2] = np.nan; Ts[-2:] = np.nan
for name, v in q.items():
    m = ok & np.isfinite(Ts)
    c = np.corrcoef(Ts[m], v[m])[0, 1]
    sl = np.polyfit(Ts[m], v[m], 1)[0]
    # lag scan: v(t) against T(t - lag), lag in minutes
    best = None
    for lag in range(-30, 91):
        Tl = np.roll(Ts, lag)
        mm = m & np.isfinite(Tl)
        if lag > 0: mm[:lag] = False
        if lag < 0: mm[lag:] = False
        cc = np.corrcoef(Tl[mm], v[mm])[0, 1]
        if best is None or abs(cc) > abs(best[1]):
            best = (lag, cc, np.polyfit(Tl[mm], v[mm], 1)[0])
    print(f"{name}: r {c:+.3f}, slope {sl:+.2f}/K at lag 0; best lag {best[0]} min r {best[1]:+.3f} slope {best[2]:+.2f}/K;"
          f" range {np.nanmin(v):.1f}..{np.nanmax(v):.1f}")
# print hourly table
for i in range(0, len(tt), 30):
    if ok[i]:
        print(rows[i][0].strftime("%H:%M"), f"T {T[i]:.1f}", " ".join(f"{n} {v[i]:+8.1f}" for n, v in q.items()))
