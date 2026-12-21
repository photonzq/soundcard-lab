"""Plan Section 128: band-limiting beyond the edges.

1. A jump in the n-th derivative of a periodic waveform gives harmonics falling as 1/k^(n+1) (n = 0 a step, 1 a corner,
   2 a jump in curvature, ...). Sampled as it is, the lowest harmonic above fs/2, k ~ fs / (2 f0), folds back at about
   (2 f0 / fs)^(n+1) of the fundamental (Eq. 496): printed for f0 = 100 Hz, 1 kHz and 10 kHz at 48 kHz, n = 0 to 5, and
   checked against the exact series for a square (n = 0), a triangle (n = 1) and a parabolic wave (n = 2), each as
   its Fourier coefficients' ratio at the first harmonic above fs/2 to the fundamental's.
2. Amplitude modulation of a band-limited square by a sine: the product is formed sample by sample, so the wave's
   content near fs/2 moved up by the modulating frequency f_m folds back. For a 1 kHz square at 48 kHz, modulated 100 %
   by a sine of f_m, the largest folded sideband: (1/k) G(k f0 / fs) (m / 2) over the odd k with k f0 + f_m > fs/2,
   G being the engine's edge kernel's response (pulse_noncommensurate.kernel_response).
3. The raised-cosine ramp of the envelope (generator.cpp, envelope): its second derivative jumps at its ends, so a
   periodic burst's envelope has lines falling as 1/k^3 of the burst rate; printed for a ramp of 10 ms and bursts every
   0.1 s, the level of the envelope's line nearest fs/2 relative to its fundamental line.
No arguments.
"""
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pulse_noncommensurate as pn  # noqa: E402

FS = 48000.0
print("1. folded level of the lowest harmonic above fs/2, about (2 f0 / fs)^(n+1) re the fundamental (Eq. 496), dB")
print("   n:        " + "".join(f"{n:>8d}" for n in range(6)))
for f0 in (100.0, 1000.0, 10000.0):
    print(f"   {f0:7.0f} Hz " + "".join(f"{20 * (n + 1) * math.log10(2 * f0 / FS):8.1f}" for n in range(6)))
f0 = 997.0
k1 = int(math.ceil(FS / 2 / f0))
k1 += (k1 % 2 == 0)                         # the square's and triangle's harmonics are odd
print(f"   exact at 997 Hz (first odd harmonic above fs/2: k = {k1}): square 1/k {20 * math.log10(1 / k1):.1f} dB, "
      f"triangle 1/k^2 {20 * math.log10(1 / k1 ** 2):.1f} dB, parabolic 1/k^3 {20 * math.log10(1 / k1 ** 3):.1f} dB; "
      f"Eq. 496: {20 * math.log10(2 * f0 / FS):.1f}, {40 * math.log10(2 * f0 / FS):.1f}, "
      f"{60 * math.log10(2 * f0 / FS):.1f} dB")
print("2. 1 kHz band-limited square at 48 kHz, 100 % AM by a sine of f_m: largest sideband folded back over fs/2")
f0 = 1000.0
ks = np.arange(1, 48, 2)
G = np.abs(pn.kernel_response(ks * f0 / FS))
for fm in (100.0, 1000.0, 3000.0, 5000.0, 10000.0):
    over = ks * f0 + fm > FS / 2
    lev = (1.0 / ks) * G * 0.5
    i = int(np.argmax(np.where(over, lev, 0.0)))
    folded = FS - (ks[i] * f0 + fm)
    print(f"   f_m = {fm:6.0f} Hz: harmonic {ks[i]} ({ks[i] * f0 / 1000:.0f} kHz, kernel {20 * math.log10(G[i]):7.1f} dB) "
          f"+ f_m folds to {folded:7.0f} Hz at {20 * math.log10(lev[i]):7.1f} dB re the fundamental")
print("3. a burst every 0.1 s with 10 ms raised-cosine ramps: envelope lines at multiples of 10 Hz falling as 1/k^3;")
kn = FS / 2 / 10.0
print(f"   the line nearest fs/2 is harmonic {kn:.0f} of the burst rate, about {60 * math.log10(1 / kn):.0f} dB re the "
      f"first, before the ramp's own 1/(1 - (k T_r f_b)^2) shape lowers it further")
