"""Numbers of plan Section 106.9, the STI's test noise built when it is added.

For one period of N = 65536 frames at 48 kHz: each octave's bins (the base-10 band of IEC 61260-1, midband
1000 x 10^(0.3 m) Hz, m = -3 .. 3, edges 10^(+-0.15) of the midband, plan Eq. 174), the sum of 1/k over them, the
octave's gain g = sqrt(10^(T/10) / sum 1/k) of Eq. 438 with T from IEC 60268-16:2020 Table A.4 (as benchmark A-21 of
the Architectural Institute of Japan prints it), and the octave's power from the gains, which must equal 10^(T/10).
Then the spread of a random noise's octave level measured over T_m seconds, 10 log10(e) / sqrt(B T_m) dB for an
octave of bandwidth B: about 2 B T_m independent samples, each square of a Gaussian sample with variance 2 sigma^4,
so their mean has the relative standard deviation 1 / sqrt(B T_m) (plan Section 106.9 shows the steps). Then the
table's memory and the size of a shipped recording. No arguments; prints a table.
"""
import math

FS = 48000.0            # Hz, the Linux test computer's rate in the checks
N = 65536               # frames, the period the Generator dialog offers by default (generator.html, d-period)
TABLE_A4 = [-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0]   # dB, IEC 60268-16:2020 Table A.4 as A-21 prints it
NAMES = ["125 Hz", "250 Hz", "500 Hz", "1 kHz", "2 kHz", "4 kHz", "8 kHz"]


def octave_of(f):
    for m in range(-3, 4):
        fm = 1000.0 * 10 ** (0.3 * m)
        if fm * 10 ** -0.15 <= f < fm * 10 ** 0.15:
            return m + 3
    return -1


df = FS / N
print(f"bin spacing {df:.9f} Hz; period {N / FS:.4f} s")
bins = {o: [] for o in range(7)}
for k in range(1, N // 2):
    o = octave_of(k * df)
    if o >= 0:
        bins[o].append(k)
print(f"{'octave':>7} {'midband':>9} {'edges (Hz)':>20} {'bins':>11} {'count':>6} {'sum 1/k':>9} {'T':>6}"
      f" {'gain':>9} {'power':>9} {'10^(T/10)':>9} {'B (Hz)':>8} {'spread 10 s':>11}")
for o in range(7):
    fm = 1000.0 * 10 ** (0.3 * (o - 3))
    lo, hi = fm * 10 ** -0.15, fm * 10 ** 0.15
    ks = bins[o]
    s = sum(1.0 / k for k in ks)
    t = TABLE_A4[o]
    g = math.sqrt(10 ** (t / 10) / s)
    power = sum(g * g / k for k in ks)
    b = hi - lo
    spread = 10 * math.log10(math.e) / math.sqrt(b * 10.0)
    print(f"{NAMES[o]:>7} {fm:9.2f} {lo:9.2f}-{hi:10.2f} {ks[0]:5d}-{ks[-1]:5d} {len(ks):6d} {s:9.6f} {t:6.1f}"
          f" {g:9.6f} {power:9.6f} {10 ** (t / 10):9.6f} {b:8.1f} {spread:9.3f} dB")
# The periodic noise over the same 10 s: the whole periods give the period's mean power exactly; only the part T_p
# beyond them spreads, its mean power with the relative deviation 1 / sqrt(B T_p), weighted by T_p / T_m.
TM = 10.0
tp = TM - math.floor(TM / (N / FS)) * (N / FS)
print(f"periodic noise over {TM:.0f} s: {math.floor(TM / (N / FS))} whole periods and {tp:.4f} s beyond them")
for o in range(7):
    fm = 1000.0 * 10 ** (0.3 * (o - 3))
    b = fm * (10 ** 0.15 - 10 ** -0.15)
    rel = math.sqrt(tp / b) / TM
    print(f"  {NAMES[o]:>7}: relative {rel:.5f}, {10 * math.log10(math.e) * rel:.4f} dB")
k8 = [k for k in range(1, 4096 // 2) if octave_of(k * FS / 4096) == 0]
s8 = sum(1.0 / k for k in k8)
print(f"period 4096: the 125 Hz octave's bins {k8[0]}-{k8[-1]} ({len(k8)}), sum 1/k {s8:.6f} against 0.3 ln 10 ="
      f" {0.3 * math.log(10):.6f}, {10 * math.log10(s8 / (0.3 * math.log(10))):.4f} dB")
print(f"band holding all seven octaves: {1000 * 10 ** -1.05:.3f} Hz to {1000 * 10 ** 1.05:.1f} Hz")
print(f"table while it plays: {4 * N} bytes = {4 * N / 1024:.0f} KiB (float32, one per source)")
# engine/src/generator.cpp: the spectrum (N + 2 doubles), the inverse transform's output (N doubles) and the table
# (N floats) exist together in table_from_spectrum; the spectrum is freed before gen_add_table copies the table.
build = max(8 * (N + 2) + 8 * N + 4 * N, 4 * N + 4 * N)
print(f"largest set of buffers while it is built (spectrum, inverse, table): {build} bytes "
      f"= {build / 1024 / 1024:.2f} MiB, besides the transform's plan")
wav = 60 * 48000 * 2 * 3
print(f"a shipped recording, 60 s, two channels, 24 bits at 48 kHz: {wav} bytes = {wav / 1e6:.2f} MB")
