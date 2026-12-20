"""How much the cut at the start moves the room parameters of Section 47 (plan Section 106.11): on the cross-check's
echo response r5 (a direct spike, a diffuse decay with T = 0.6 s, an echo 150 ms later), each octave filtered as
room_acoustics.cpp's octave_sos does, here SciPy's 3rd-order Butterworth band-pass (six poles, edges 10^(+-0.15) of
the base-10 midband; plan Section 106.5), run on the time-reversed response from the start (the first sample within 0.1 s before the peak that reaches -20 dB) to the
end. C50, C80, D50 and the centre time Ts from the octave's energy, once cut at the start as built, and once with
0.3 s of zeros before the start, the energy that falls in them counted as arriving at the start (time 0).
Argument: the folder of gen_sti_cross_cases.py's files.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import signal

d = Path(sys.argv[1])
fs = 48000
h = np.fromfile(d / "r5.f32", "<f4").astype(float)
peak = int(np.argmax(np.abs(h)))
start = peak
for f in range(max(0, peak - int(0.1 * fs)), peak + 1):
    if abs(h[f]) >= 0.1 * abs(h[peak]):
        start = f
        break
x = h[start:]
pad = int(0.3 * fs)


def params(e):
    t = np.arange(e.size) / fs
    tot = e.sum()
    e50, e80 = e[t < 0.05].sum(), e[t < 0.08].sum()
    return 10 * np.log10(e50 / (tot - e50)), 10 * np.log10(e80 / (tot - e80)), e50 / tot, 1000 * (t * e).sum() / tot


print(f"{'octave':>8} {'':>6} {'C50 dB':>7} {'C80 dB':>7} {'D50':>6} {'Ts ms':>6}")
for m in (-3, -1, 1):
    fm = 1000 * 10 ** (0.3 * m)
    f1, f2 = fm * 10 ** -0.15, fm * 10 ** 0.15
    sos = signal.butter(3, [f1, f2], "bandpass", fs=fs, output="sos")
    cut = signal.sosfilt(sos, x[::-1])[::-1] ** 2
    y = signal.sosfilt(sos, np.concatenate([np.zeros(pad), x])[::-1])[::-1] ** 2
    padded = y[pad:].copy()
    padded[0] += y[:pad].sum()          # the energy moved before the start, counted at the start
    for name, e in (("cut", cut), ("padded", padded)):
        c50, c80, d50, ts = params(e)
        print(f"{fm:8.0f} {name:>6} {c50:7.2f} {c80:7.2f} {d50:6.3f} {ts:6.1f}")
