"""Numbers of plan Section 106 (the STI design), printed with their inputs.

1. The A-weighted level of IEC 60268-16:2020 Table A.4's male speech spectrum: its octave levels relative to the
   A-weighted speech level are -2.5, 0.5, 0, -6, -12, -18 and -24 dB at 125 Hz to 8 kHz (as printed on the AIJ
   benchmark A-21 page, https://news-sv.aij.or.jp/kankyo/s24/benchmark/a21/a21.html, "Table A.4"); weighted by the
   analytic A curve of IEC 61672-1 Annex E (poles 20.598997, 107.65265, 737.86223 and 12194.217 Hz, normalised to
   0 dB at 1 kHz, as engine/src/meters.cpp and gateway/src/measure.cpp use them) at the nominal centres, they should
   sum to 0 dB.
2. The octave levels of the engine's periodic speech-shaped noise (engine/src/generator.cpp, gen_add_periodic_noise:
   amplitude f/hypot(f, 150 Hz)/hypot(1, f/500 Hz) per bin, so power density proportional to its square), over the
   base-10 octaves of plan Eq. 174 (edges f_m 10^(+-0.15)), relative to its own A-weighted level, against Table A.4.
3. The attenuation of an n-th order Butterworth band-pass of one base-10 octave at the centre of the next octave:
   Omega = (f/f_m - f_m/f)/(10^0.15 - 10^-0.15) at f = 2 f_m, A = 10 log10(1 + Omega^(2n)); and the smallest n
   giving 42 dB, the attenuation that MATLAB's speechTransmissionIndex.m states for IEC 60268-16:2020 A.3.2.2.
Run: python sti_design_numbers.py
"""
import math

BANDS = [125, 250, 500, 1000, 2000, 4000, 8000]
TABLE_A4 = [-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0]


def a_weight_db(f):
    f1, f2, f3, f4 = 20.598997, 107.65265, 737.86223, 12194.217
    r = (f4 ** 2 * f ** 4) / ((f ** 2 + f1 ** 2) * math.sqrt((f ** 2 + f2 ** 2) * (f ** 2 + f3 ** 2))
                              * (f ** 2 + f4 ** 2))
    return 20 * math.log10(r)


a1k = a_weight_db(1000.0)
aw = [a_weight_db(f) - a1k for f in BANDS]
print("1. A-weighting at the nominal centres (dB):", " ".join(f"{x:+.2f}" for x in aw))
total = 10 * math.log10(sum(10 ** ((t + a) / 10) for t, a in zip(TABLE_A4, aw)))
print(f"   Table A.4's octave levels, A-weighted and summed: {total:+.3f} dB")

# 2. The engine's speech-shaped noise: integrate the power density over each base-10 octave (1 Hz steps, midpoint)
levels = []
for m in range(-3, 4):
    fm = 1000 * 10 ** (0.3 * m)
    lo, hi = fm * 10 ** -0.15, fm * 10 ** 0.15
    n = int(hi - lo)
    df = (hi - lo) / n
    p = 0.0
    for i in range(n):
        f = lo + (i + 0.5) * df
        a = f / math.hypot(f, 150.0) / math.hypot(1.0, f / 500.0)
        p += a * a * df
    levels.append(10 * math.log10(p))
la = 10 * math.log10(sum(10 ** ((x + a) / 10) for x, a in zip(levels, aw)))
rel = [x - la for x in levels]
print("2. Engine speech-shaped noise re its A level:", " ".join(f"{x:+.1f}" for x in rel))
print("   Table A.4:                                ", " ".join(f"{x:+.1f}" for x in TABLE_A4))
print("   difference:                               ", " ".join(f"{x - t:+.1f}" for x, t in zip(rel, TABLE_A4)))

# 3. Butterworth band-pass attenuation at the next octave's centre
omega = (2.0 - 0.5) / (10 ** 0.15 - 10 ** -0.15)
print(f"3. Omega at the next centre: (2 - 0.5)/(10^0.15 - 10^-0.15) = {omega:.4f}")
for n in range(3, 9):
    print(f"   order {n}: {10 * math.log10(1 + omega ** (2 * n)):.1f} dB")
n42 = math.ceil(4.2 / (2 * math.log10(omega)))
print(f"   smallest order for 42 dB: 2n >= 4.2/log10(Omega) = {4.2 / math.log10(omega):.2f}, n = {n42}")
