"""The levels of the two lock-in records of gain_stability.md compared (Section 8.1): each level in dBFS with a
full-scale sine at 0 dBFS (20 log10(R sqrt 2), the note's Section 1 convention), each level's change in dB between the
records, the change of the ratio R1/R2 and of the product R1 R2, and the mismatch of the output's two legs that an
exchange of the legs between the inputs would imply (R1'/R1 = B/A and R2'/R2 = A/B for leg amplitudes A and B).

    python compare_record_levels.py
The levels are the records' means as gain_stability.md states them (Sections 1 and 8.1).
"""
import math

FIRST = (0.284737, 0.444749)   # gain_stability.md, Section 1: R1, R2 of the 11.6 h record (FS rms)
SECOND = (0.272262, 0.465052)  # Section 8.1: R1, R2 of the second record (lockin_temperature.py's output)


def dbfs(r):
    return 20 * math.log10(r * math.sqrt(2))


for name, (r1, r2) in (("first", FIRST), ("second", SECOND)):
    print(f"{name}: R1 {r1:.6f} FS rms = {dbfs(r1):+.3f} dBFS, R2 {r2:.6f} = {dbfs(r2):+.3f} dBFS, "
          f"R1/R2 {r1 / r2:.6f} ({20 * math.log10(r1 / r2):+.3f} dB), R1 R2 {r1 * r2:.6f}")
d1 = 20 * math.log10(SECOND[0] / FIRST[0])
d2 = 20 * math.log10(SECOND[1] / FIRST[1])
dp = SECOND[0] * SECOND[1] / (FIRST[0] * FIRST[1]) - 1
print(f"change: R1 {d1:+.4f} dB, R2 {d2:+.4f} dB, ratio {d1 - d2:+.4f} dB, product {dp * 1e6:+.0f} ppm "
      f"({20 * math.log10(1 + dp):+.4f} dB)")
print(f"legs exchanged: B/A = {SECOND[0] / FIRST[0]:.5f} ({d1:+.3f} dB) from input 1, A/B = {SECOND[1] / FIRST[1]:.5f} "
      f"({d2:+.3f} dB) from input 2; mismatch |A/B - 1| = {abs(FIRST[0] / SECOND[0] - 1) * 100:.2f} %")
