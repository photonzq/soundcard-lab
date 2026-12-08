"""Replace the loop of measure.crossing_frequency with the same rule in array operations, and compare both on test
signals before writing."""
import pathlib
import sys

import numpy as np

P = pathlib.Path(r"frontend\scm_client\measure.py")
src = P.read_text(encoding="utf-8")

old = '''    lo = y < m - h
    times = []
    armed = False
    for i in range(1, len(y)):
        if lo[i - 1]:
            armed = True
        if armed and y[i - 1] < m <= y[i]:
            d = y[i] - y[i - 1]
            times.append(i - 1 + ((m - y[i - 1]) / d if d != 0 else 1.0))
            armed = False
    if len(times) < 2:
        return None
    return (len(times) - 1) * fs / (times[-1] - times[0])
'''
new = '''    # A rising crossing between frames i - 1 and i counts if the signal was below m - h at some frame since the
    # previous crossing (counted or not), or since the start for the first one: the hysteresis, without a loop.
    cand = np.nonzero((y[:-1] < m) & (y[1:] >= m))[0] + 1
    if len(cand) < 2:
        return None
    idx = np.arange(len(y))
    last_lo = np.maximum.accumulate(np.where(y < m - h, idx, -1))
    prev = np.concatenate(([0], cand[:-1]))
    cand = cand[last_lo[cand - 1] >= prev]
    if len(cand) < 2:
        return None
    a, b = y[cand - 1], y[cand]
    d = b - a
    times = cand - 1 + np.where(d != 0, (m - a) / np.where(d != 0, d, 1.0), 1.0)
    return (len(times) - 1) * fs / (times[-1] - times[0])
'''
assert src.count(old) == 1
ns = {}
loop_src = "import numpy as np\ndef loop(y, fs):\n    y = np.asarray(y, dtype=np.float64)\n    m = float(y.mean())\n" \
           "    h = 0.1 * 0.5 * float(y.max() - y.min())\n    if h <= 0:\n        return None\n" + old
vec_src = "import numpy as np\ndef vec(y, fs):\n    y = np.asarray(y, dtype=np.float64)\n    m = float(y.mean())\n" \
          "    h = 0.1 * 0.5 * float(y.max() - y.min())\n    if h <= 0:\n        return None\n" + new
exec(loop_src, ns)
exec(vec_src, ns)
rng = np.random.default_rng(1)
fs = 48000
worst = 0.0
for trial in range(300):
    n = int(rng.integers(50, 30000))
    f = float(rng.uniform(5, 15000))
    t = np.arange(n) / fs
    kind = trial % 4
    if kind == 0:
        y = np.sin(2 * np.pi * f * t + rng.uniform(0, 6.3))
    elif kind == 1:
        y = np.sign(np.sin(2 * np.pi * f * t)) + 0.3 * rng.standard_normal(n)
    elif kind == 2:
        y = rng.standard_normal(n)
    else:
        y = np.sin(2 * np.pi * f * t) + 0.05 * np.sin(2 * np.pi * 7 * f * t) + 0.2 * rng.standard_normal(n)
    r1, r2 = ns["loop"](y, fs), ns["vec"](y, fs)
    if (r1 is None) != (r2 is None):
        print("MISMATCH none", trial, r1, r2)
        sys.exit(1)
    if r1 is not None:
        worst = max(worst, abs(r1 - r2) / r1)
print(f"300 signals: loop and array versions agree, largest relative difference {worst:.3g}")
if worst > 1e-12:
    sys.exit(1)
P.write_text(src.replace(old, new), encoding="utf-8")
print("written")
