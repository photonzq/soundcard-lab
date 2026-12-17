"""Numbers of jtest_protocol.md: the floor per bin of an input with dynamic range D over 20 kHz (Eq. 3) and the jitter at
that floor and at the floor plus the reading's margin (Eq. 2); the spread of an averaged bin's level, 10 log10(e) /
sqrt(K) dB, and the time an average of K frames of 65 536 points takes at half overlap; and the factor
2 |sin(pi f_j tau)| by which a jitter of a clock shared by the converter and the input reaches the measurement, for
delays tau between the converter's conversion and the input's sampling of 1, 10 and 100 us (cases, not measured
delays) at the jitter frequencies of the lines 47 and 49 (f_s/192), 35 and 61 (13 f_s/192) and 1 (47 f_s/192).
Prints only.

Run: python jtest_protocol_numbers.py
"""
import math

fs, n, B = 48000.0, 65536, 20000.0
nenbw = 2.6319050  # the 7-term Blackman-Harris window (framework_plan.md, Table 123)
tone = 20 * math.log10(math.sqrt(2) / 2)
w = 2 * math.pi * fs / 4

print("Floor per bin (Eq. 3) and jitter at the floor (Eq. 2), 7-term window, 48 kHz, 65 536 points")
for D in (110.0, 120.0):
    F = -D - 10 * math.log10(B) + 10 * math.log10(nenbw * fs / n)
    R = F - tone
    J = 4 * 10 ** (R / 20) / w
    print(f"  D {D:.0f} dB: F {F:.2f} dBFS, R {R:.2f} dBc (tone at {tone:.2f} dBFS), J at the floor {J * 1e12:.3f} ps, "
          f"with a margin of 10 dB {J * 10 ** (10 / 20) * 1e12:.3f} ps")

print("\nThe spread of an averaged bin, 10 log10(e) / sqrt(K), and the time of K frames at half overlap")
for K in (8, 32, 100, 300):
    t = (K + 1) * n / 2 / fs
    print(f"  K {K:4d}: {10 * math.log10(math.e) / math.sqrt(K):.2f} dB, {t:.1f} s")

print("\nA shared clock's jitter as the measurement sees it: 2 |sin(pi f_j tau)|")
for name, fj in (("f_s/192 (lines 47, 49)", fs / 192), ("13 f_s/192 (lines 35, 61)", 13 * fs / 192),
                 ("47 f_s/192 (line 1)", 47 * fs / 192)):
    row = []
    for tau in (1e-6, 10e-6, 100e-6):
        g = 2 * abs(math.sin(math.pi * fj * tau))
        row.append(f"tau {tau * 1e6:.0f} us: {g:.4f} ({20 * math.log10(g):.1f} dB)")
    print(f"  f_j {fj:.0f} Hz {name}: " + "; ".join(row))

print("\nA sideband of -110 dBc at 12 kHz as a jitter (Eq. 2):", f"{4 * 10 ** (-110 / 20) / w * 1e12:.1f} ps")
