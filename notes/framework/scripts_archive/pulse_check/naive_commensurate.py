"""Plan Section 126.7: what the naive square does when its period is a whole number of frames, f = fs / N. Its
samples then repeat every N frames, so every folded harmonic lands on a harmonic of f and no line falls between them;
instead each harmonic below fs / 2 carries the sum of all the harmonics that fold onto it. For a 50 % square of N even
(N/2 frames high, N/2 low) the DFT gives the odd harmonic k an amplitude (4A / N) / sin(pi k / N), against 4A / (pi k)
for the square itself: a ratio (pi k / N) / sin(pi k / N). Printed for N = 48 (1000 Hz at 48 kHz) and checked by an FFT
of the naive samples; and the naive edge's timing error at a period of no whole number of frames. No arguments.
"""
import math

import numpy as np

FS, A, N = 48000.0, 0.5, 48
x = np.where(np.arange(N) < N // 2, A, -A)
X = np.fft.rfft(x)
print(f"50 % square, N = {N} ({FS / N:g} Hz at {FS / 1000:g} kHz): odd harmonic k, the naive amplitude against "
      "4A/(pi k)")
for k in (1, 3, 5, 11, 15, 19, 21, 23):
    fft_amp = 2 * abs(X[k]) / N
    formula = (4 * A / N) / math.sin(math.pi * k / N)
    ideal = 4 * A / (math.pi * k)
    print(f"  k = {k:2d} ({k * FS / N / 1000:5.1f} kHz): FFT {fft_amp:.6f}, formula {formula:.6f}, ideal {ideal:.6f}, "
          f"ratio {formula / ideal:.4f} = {20 * math.log10(formula / ideal):+.3f} dB")
print(f"a naive edge at a period of no whole number of frames: the samples switch at the first frame after it, so the "
      f"rebuilt edge lies midway between that frame and the one before, up to half a frame from its true time, "
      f"{0.5e6 / FS:.1f} us at {FS / 1000:g} kHz")
