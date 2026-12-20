"""The program's steps for the echo response r5's 500 Hz octave in Python (plan Section 106.11): the start as Section 47
finds it, the 8th-order band-pass run backward from the start (as built), and with 20, 50, 100 and 200 ms of zeros before
it; then the time after which each octave band-pass leaves 1e-6 and 1e-9 of its energy. Argument: the cases folder."""
import sys
import numpy as np
from scipy import signal
F = np.array([10 ** ((n - 2) / 10) for n in range(14)])
def mtf(e, fs):
    t = np.arange(e.size) / fs
    return np.array([abs(np.sum(e * np.exp(-2j * np.pi * f * t))) / np.sum(e) for f in F])
fs = 48000
h = np.fromfile(sys.argv[1] + "/r5.f32", "<f4").astype(float)
peak = int(np.argmax(np.abs(h))); start = peak
for f in range(max(0, peak - 4800), peak + 1):
    if abs(h[f]) >= 0.1 * abs(h[peak]): start = f; break
x = h[start:]
k = 2; fm = 1000 * 10 ** (0.3 * (k - 3)); f1, f2 = fm * 10 ** -0.15, fm * 10 ** 0.15
sos = signal.butter(8, [f1, f2], "bandpass", fs=fs, output="sos")
cut = signal.sosfilt(sos, x[::-1])[::-1]
print("start sample", start)
print("cut at start   ", " ".join(f"{v:6.3f}" for v in mtf(cut ** 2, fs)))
for pad_ms in (20, 50, 100, 200):
    p = int(pad_ms * fs / 1000)
    xp = np.concatenate([np.zeros(p), x])
    y = signal.sosfilt(sos, xp[::-1])[::-1]
    print(f"zeros {pad_ms:3d} ms   ", " ".join(f"{v:6.3f}" for v in mtf(y ** 2, fs)))
# how long each octave's 8th-order band-pass rings: the time after which 1e-6 of its impulse response's energy is left
for k in range(7):
    fm = 1000 * 10 ** (0.3 * (k - 3)); f1, f2 = fm * 10 ** -0.15, fm * 10 ** 0.15
    sos = signal.butter(8, [f1, f2], "bandpass", fs=fs, output="sos")
    imp = np.zeros(int(0.5 * fs)); imp[0] = 1
    g = signal.sosfilt(sos, imp) ** 2
    rem = 1 - np.cumsum(g) / g.sum()
    t6 = np.argmax(rem < 1e-6) / fs * 1000; t9 = np.argmax(rem < 1e-9) / fs * 1000
    print(f"octave {fm:7.1f} Hz: energy left under 1e-6 after {t6:6.1f} ms, under 1e-9 after {t9:6.1f} ms")
