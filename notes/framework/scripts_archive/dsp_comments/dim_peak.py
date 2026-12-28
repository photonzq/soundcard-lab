"""The DIM presets' largest sample before arb_preset scales the table to a peak of 1 (gateway/src/arb_table.cpp,
arb_preset "dim30"/"dim100"): the same Fourier series and 15 kHz sine, for the fallback table (fs = 0) and native
tables at 44.1, 48, 96 and 192 kHz. Prints, per corner and rate, the square wave's peak and the sum's.
Usage: python -I dim_peak.py
"""
import numpy as np
def table(fc, fs):
    if fs > 0:
        N = int(round(fs / 150)); fmax = 0.495 * fs
    else:
        N = 2560; fmax = 192000.0
    i = np.arange(N); acc = np.zeros(N)
    h = 1
    while h * 21 <= (N - 1) // 2 and 3150.0 * h < fmax:
        r = 3150.0 * h / fc
        acc += 4 / (np.pi * h) / np.sqrt(1 + r * r) * np.sin(2 * np.pi * h * 21 * i / N - np.arctan(r))
        h += 2
    sq = acc.copy()
    if 100 <= (N - 1) // 2 and 15000.0 < fmax:
        acc += 0.25 * np.sin(2 * np.pi * 100 * i / N)
    return np.abs(sq).max(), np.abs(acc).max()
for fc in (30000.0, 100000.0):
    for fs in (0, 44100, 48000, 96000, 192000):
        print(fc, fs, table(fc, fs))
