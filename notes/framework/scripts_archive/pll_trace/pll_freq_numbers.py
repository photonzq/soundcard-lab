"""Numbers of plan Section 92 (the PLL's frequency in the lock-in's traces and recording): the spacing of 32-bit floats
at a frequency f, 2^(floor(log2 f) - 23) (Eq. 343); the natural frequency of the PLL's loop, f_n = omega_n / (2 pi)
with omega_n = 2 B_L / (zeta + 1 / (4 zeta)) and zeta = 1 / sqrt(2) (engine/src/pll.h), for the loop bandwidths of
the plan's Table 38 row (0.1, 1, 10 Hz) (Eq. 345), and the largest B_L whose f_n stays below the 5 Hz that snapshots at
10 a second can follow; the page's history ring at 100 000 frames of 8 + 4 + 4 C bytes for C = 16, 20 and 24 values
(Eq. 344); the bytes on disk for one PLL's frequency as two 32-bit floats over 10 h at 100 and 960 Sa/s. Prints only.

Run: python pll_freq_numbers.py
"""
import math

print("Spacing of 32-bit floats at f (Eq. 343)")
for f in (1000.0, 12000.0, 20000.0):
    ulp = 2.0 ** (math.floor(math.log2(f)) - 23)
    print(f"  f {f:7.0f} Hz: {ulp:.3e} Hz, relative {ulp / f:.2e}")

zeta = 1 / math.sqrt(2)
k = 2 / (zeta + 1 / (4 * zeta))
print(f"\nomega_n = {k:.5f} B_L rad/s; f_n = {k / (2 * math.pi):.5f} B_L Hz (Eq. 345)")
for bl in (0.1, 1.0, 10.0):
    print(f"  B_L {bl:5.1f} Hz: f_n {k * bl / (2 * math.pi):.4f} Hz")
print(f"  f_n below 5 Hz for B_L below {5 / (k / (2 * math.pi)):.1f} Hz")

print("\nThe page's ring of 100 000 frames, 8 + 4 + 4 C bytes a frame (Eq. 344)")
for c in (16, 20, 24):
    b = 8 + 4 + 4 * c
    print(f"  C {c}: {b} bytes a frame, {b * 100000 / 1e6:.1f} MB")

print("\nOne PLL's frequency as two 32-bit floats (8 bytes a frame) over 10 h")
for r in (100.0, 960.0):
    print(f"  {r:.0f} Sa/s: {8 * r * 36000 / 1e6:.1f} MB")
