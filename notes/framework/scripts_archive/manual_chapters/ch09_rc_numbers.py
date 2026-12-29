"""The numbers that the manual's Chapter 9 quotes from its stepped-sine example, read from the result that
fra_pictures.py saved (<prefix>result_run<N>.json, the page's `result`): a stepped sine of 100 Hz to 60 kHz through an
RC network wired from an interface's output 1 to its input 1, with the automatic level and the automatic refinement.

The rows are those of interfaces.md, Section 13 (fra_result): 0 the frequencies, 1 and 2 H1's gain in dB and phase in
degrees (here normalized at 1 kHz, the gain divided by norm_db), 10 the SNR in dB, 11 the drive in dBFS and 12 the
automatic level's mark (engine/src/auto_level.h, AutoLevelMark: 0 in the band, 1 at a ceiling, 2 turned back, 3 at
the count of measurements, 4 left out). It prints:
- the points and how many lie on the grid (20 log-spaced from 100 Hz to 60 kHz, and the 1 kHz point of Normalize) and
  how many the refinement added, with the grid's spacing in decades and the gain's change across one grid interval;
- the gain at 1 kHz before the normalization (norm_db) and the slope of the gain against log10 f by least squares,
  over 100 Hz to 10 kHz and over the whole band;
- the phase at the first and the last point, and the SNR's range;
- the drive's range, the highest frequency still at the ceiling, and the count of each mark.

Usage: python ch09_rc_numbers.py <result json>
"""
import json
import math
import sys

data = json.load(open(sys.argv[1], encoding="utf-8"))
rows = data["rows"]
f = rows[0]
n = len(f)
db, deg = rows[1], rows[2]
snr = rows[10] if len(rows) > 10 else [None] * n
drive = rows[11] if len(rows) > 11 else [None] * n
marks = rows[12] if len(rows) > 12 else [None] * n

# the grid: 20 points spaced evenly in log f from Start to Stop (fra.html's defaults kept), and 1 kHz for Normalize
LOW, HIGH, POINTS = 100.0, 60000.0, 20
grid = [LOW * (HIGH / LOW) ** (k / (POINTS - 1)) for k in range(POINTS)] + [1000.0]
on_grid = [x for x in f if any(abs(x - g) / g < 1e-6 for g in grid)]
step_dec = math.log10(HIGH / LOW) / (POINTS - 1)
print(f"points {n}: on the grid {len(on_grid)}, added by the refinement {n - len(on_grid)}")
# the points added in each interval of the 20 log-spaced points (the 1 kHz point counted with the grid)
edges = sorted(grid[:POINTS])
added = [x for x in f if x not in on_grid]
per = [sum(1 for x in added if edges[k] < x < edges[k + 1]) for k in range(POINTS - 1)]
print(f"points added per grid interval, from the lowest: {per}")
print(f"the grid's spacing: log10({HIGH:g}/{LOW:g}) / {POINTS - 1} = {step_dec:.4f} decade, a ratio of "
      f"{10 ** step_dec:.4f}")


def slope(lo, hi):
    """dB per decade of the gain against log10 f by least squares, over [lo, hi]."""
    pts = [(math.log10(x), y) for x, y in zip(f, db) if lo <= x <= hi and y is not None]
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
    return sxy / sxx, len(pts)


s1, k1 = slope(100, 10000)
s2, k2 = slope(100, 60000)
print(f"gain at 1 kHz before the normalization (norm_db): {data.get('norm_db'):.2f} dB")
print(f"slope 100 Hz to 10 kHz: {s1:.2f} dB/decade over {k1} points; 100 Hz to 60 kHz: {s2:.2f} dB/decade over {k2}")
print(f"gain change across one grid interval at that slope: {s1:.2f} x {step_dec:.4f} = {s1 * step_dec:.2f} dB "
      f"(the refinement's threshold: 2 dB)")
print(f"gain at {f[0]:.1f} Hz {db[0]:.2f} dB, at {f[-1]:.1f} Hz {db[-1]:.2f} dB (re 1 kHz)")
print(f"phase at {f[0]:.1f} Hz {deg[0]:.2f} deg, at {f[-1]:.1f} Hz {deg[-1]:.2f} deg")
unwrapped = data.get("unwrapped_phase_deg")  # an impulse's, unwrapped by the gateway on its dense grid
if not unwrapped:  # a stepped sine's: unwrapped point to point from the first point, as the plot draws it
    unwrapped = [deg[0]]
    for v in deg[1:]:
        unwrapped.append(v + 360.0 * round((unwrapped[-1] - v) / 360.0))
print(f"unwrapped phase at {f[0]:.1f} Hz {unwrapped[0]:.2f} deg, at {f[-1]:.1f} Hz {unwrapped[-1]:.2f} deg; the "
      f"largest step between neighbours {max(abs(b - a) for a, b in zip(unwrapped, unwrapped[1:])):.1f} deg")
vals = [v for v in snr if v is not None]
if vals:
    print(f"SNR from {min(vals):.1f} to {max(vals):.1f} dB")
dv = [(x, d, m) for x, d, m in zip(f, drive, marks) if d is not None]
if dv:
    ceiling = [x for x, d, m in dv if m == 1]
    print(f"drive from {min(d for _, d, _ in dv):.2f} to {max(d for _, d, _ in dv):.2f} dBFS; at the ceiling (mark 1) "
          f"up to {max(ceiling):.1f} Hz" if ceiling else "no point at the ceiling")
    counts = {}
    for _, _, m in dv:
        counts[m] = counts.get(m, 0) + 1
    print("marks:", ", ".join(f"{m}: {c}" for m, c in sorted(counts.items(), key=lambda t: (t[0] is None, t[0]))))
    lowest = min(dv, key=lambda t: t[1])
    print(f"the lowest drive {lowest[1]:.2f} dBFS at {lowest[0]:.1f} Hz; the drive at the last point {dv[-1][1]:.2f} "
          f"dBFS at {dv[-1][0]:.1f} Hz")
    first_below = next(((x, d) for x, d, m in dv if m == 0), None)
    if first_below:
        print(f"the first point in the band: {first_below[0]:.1f} Hz at {first_below[1]:.2f} dBFS")
print(f"sample rate {data.get('sample_rate')}, settle {data.get('settle_ms')} ms, dwell {data.get('dwell_ms')} to "
      f"{data.get('dwell_max_ms')} ms")
