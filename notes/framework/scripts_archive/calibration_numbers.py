"""Numbers of the calibration plan (framework_plan.md, Section 29), each printed with its inputs.

Full scale (FS) is a sample value of 1; a sine of peak amplitude 1 FS reads 0 dBFS. A calibration factor K is volts
per FS, so a sample s stands for K s volts and a sine of peak a FS for K a / sqrt(2) V rms. Levels: dBu re
sqrt(0.6) V = 0.7746 V, dBV re 1 V, dB SPL re 20 uPa.
Run:  python calibration_numbers.py   (the output is kept in ../research_records/calibration_numbers_output.txt)
"""
import math

DBU_REF = math.sqrt(0.6)  # 0.774597 V, 1 mW into 600 ohm
P_REF = 20e-6


def ppm_to_db(ppm):
    return 20 * math.log10(1 + ppm * 1e-6)


print("1. Level conversions for a factor K (V/FS): a full-scale sine is K/sqrt(2) V rms")
print(f"   dBu reference sqrt(0.6) = {DBU_REF:.6f} V; dBV - dBu = 20 log10({DBU_REF:.6f}) = "
      f"{20 * math.log10(DBU_REF):.4f} dB")
for k in (1.0, 2.0):  # conditions: factors chosen to show the arithmetic, not any interface's
    vfs = k / math.sqrt(2)
    print(f"   K = {k:g} V/FS: full-scale sine {vfs:.4f} V rms = {20 * math.log10(vfs):+.3f} dBV = "
          f"{20 * math.log10(vfs / DBU_REF):+.3f} dBu")

print("2. Datasheet levels against measured ones (Begus, Policardi, Drnovsek, ERK 2014, Table 1, p. 271)")
for card, meas, data in (("E-MU 0404 left", 11.64, 12.0), ("E-MU 0404 right", 12.00, 12.0),
                         ("UGM96 left", 6.71, 4.5), ("UGM96 right", 6.67, 4.5)):
    print(f"   {card}: measured {meas:+.2f} dBV, data {data:+.2f} dBV, difference {meas - data:+.2f} dB "
          f"= {100 * (10 ** ((meas - data) / 20) - 1):+.1f} % in volts")

print("3. Stability of whole interfaces, as relative changes and in dB (same paper)")
for what, rel in (("E-MU 0404, 24 h at 22.2-22.6 C, largest deviation", 3e-4),
                  ("E-MU 0404, 30 min", 5e-5), ("E-MU 0404 output, 24 h", 4e-5),
                  ("E-MU 0404 gain knob to maximum and back, largest", 1.7e-4),
                  ("E-MU 0404 gain knob touched, largest", 6e-5),
                  ("UGM96, 12 h", 2e-3)):
    print(f"   {what}: {rel:.0e} = {ppm_to_db(rel * 1e6):.4f} dB")
for card, tc in (("E-MU 0404", 3e-4), ("UGM96", -3e-4)):
    for dt in (1.0, 5.0):
        print(f"   {card}: {tc:+.0e} per C over {dt:g} C = {tc * dt:+.4f} = {20 * math.log10(1 + tc * dt):+.4f} dB")

print("4. A datasheet's flatness as a tolerance in volts")
for db in (0.05, 0.1):
    print(f"   +-{db} dB = {100 * (10 ** (db / 20) - 1):+.3f} % / {100 * (10 ** (-db / 20) - 1):+.3f} % in volts; "
          f"as a rectangular distribution, standard uncertainty {db / math.sqrt(3):.4f} dB")

print("5. Acoustic reference and the SPL of a full-scale sine")
print(f"   1 Pa rms = 20 log10(1 / 20e-6) = {20 * math.log10(1 / P_REF):.3f} dB SPL; "
      f"10 Pa = {20 * math.log10(10 / P_REF):.3f} dB SPL")
for s_mv, k in ((10.0, 1.0), (10.0, 0.1)):  # conditions, to show the arithmetic of Eq. (80)
    l_fs = 20 * math.log10((k / math.sqrt(2)) / (s_mv * 1e-3 * P_REF))
    print(f"   S = {s_mv:g} mV/Pa, K = {k:g} V/FS: full-scale sine = 20 log10(({k:g}/sqrt(2)) / ({s_mv:g} mV/Pa x "
          f"20 uPa)) = {l_fs:.2f} dB SPL; 1 Pa reads {93.979 - l_fs:+.2f} dBFS")

print("6. The compensation filter: resolution and cost of a minimum-phase FIR of N taps by uniformly partitioned")
print("   overlap-save with blocks of B frames: about 10 log2(2B) + 8 N / B operations per frame and channel")
for fs, n, b in ((48000, 8192, 512), (48000, 16384, 1024), (192000, 32768, 1024)):
    ops = 10 * math.log2(2 * b) + 8 * n / b
    print(f"   fs = {fs} Hz, N = {n}, B = {b}: resolution fs/N = {fs / n:.2f} Hz; {ops:.0f} operations per frame; "
          f"two channels {2 * fs * ops / 1e6:.0f} million per second; block latency B/fs = {1000 * b / fs:.2f} ms")
