"""Check runner for the numbers in ../recording.md (instant; no measurement).

  1. Disk rate of a raw recording, R = f_s N_ch b, per hour and per terabyte, for four stream sizes.
  2. How long a plain WAV file holds before its 32-bit sizes overflow, T = 2^32 B / R.
  3. The ring the engine allocates for a ring time T_ring: C = next_pow2(T_ring f_s) frames (engine_host.cpp), its
     duration C / f_s and its memory C N_ch b.
  4. How long a reader that the engine does not wait for may fall behind before it loses frames (Eq. 7 of the
     plan): (C - K) / f_s, with K the stream's largest write; and how long a recorder holding the ring may fall
     behind before the capture refuses packets: about C / f_s minus one packet.
  5. The memory of a queue in RAM that bridges a disk stall of T_q: M = R T_q.
Each check prints value, reference, error and tolerance.
Run:  python recording_numbers.py
"""
import sys

sys.stdout.reconfigure(encoding="utf-8")


def check(name, value, ref, tol):
    err = abs(value - ref)
    print(f"  {'ok  ' if err <= tol else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, error {err:.2g}, "
          f"tolerance {tol:.2g}")
    return err <= tol


def next_pow2(x):
    p = 1
    while p < x:
        p <<= 1
    return p


ok = True
B = 4  # bytes per sample (32-bit float in the ring)
streams = [(48_000, 2), (96_000, 2), (192_000, 2), (192_000, 8)]
print("1, 2. rates and the WAV limit")
for fs, nch in streams:
    R = fs * nch * B
    t_wav = 2 ** 32 / R
    print(f"  {fs / 1000:g} kHz x {nch} ch: R = {fs} x {nch} x {B} B = {R} B/s = {R / 1e6:.3f} MB/s, "
          f"{R * 3600 / 1e9:.2f} GB/h, {1e12 / R / 3600:.1f} h per TB; WAV limit 2^32 / R = {t_wav:.0f} s "
          f"= {t_wav / 3600:.2f} h")
ok &= check("48 kHz stereo rate (MB/s)", 48_000 * 2 * B / 1e6, 0.384, 1e-12)
ok &= check("192 kHz, 8 channels, rate (MB/s)", 192_000 * 8 * B / 1e6, 6.144, 1e-12)
ok &= check("48 kHz stereo, WAV limit (h)", 2 ** 32 / (48_000 * 2 * B) / 3600, 3.1069, 1e-4)
ok &= check("192 kHz, 8 channels, WAV limit (min)", 2 ** 32 / (192_000 * 8 * B) / 60, 11.651, 1e-3)
ok &= check("192 kHz, 8 channels, hours per TB", 1e12 / (192_000 * 8 * B) / 3600, 45.211, 1e-3)

print("3, 4. rings, the slack of a reader the engine does not wait for, and the slack of a holding recorder")
K = 9600  # largest write of the shared, timer-driven input at 48 kHz in the end-to-end runs (200 ms)
for fs, nch in [(48_000, 2), (192_000, 8)]:
    for t_ring in (10, 60):
        C = next_pow2(int(t_ring * fs))
        k = K * fs // 48_000
        print(f"  {fs / 1000:g} kHz x {nch} ch, ring {t_ring} s: C = next_pow2({int(t_ring * fs)}) = {C} frames "
              f"= {C / fs:.3f} s, {C * nch * B / 1e6:.1f} MB; slack (C - K) / f_s with K = {k}: "
              f"{(C - k) / fs:.3f} s")
C10 = next_pow2(480_000)
ok &= check("ring of 10 s at 48 kHz (frames)", C10, 524_288, 0)
ok &= check("ring of 10 s at 48 kHz (s)", C10 / 48_000, 10.9227, 1e-4)
ok &= check("slack of a reader, 10 s ring, K = 9600 (s)", (C10 - K) / 48_000, 10.7227, 1e-4)
C60 = next_pow2(2_880_000)
ok &= check("ring of 60 s at 48 kHz (frames)", C60, 4_194_304, 0)
ok &= check("slack of a reader, 60 s ring, K = 9600 (s)", (C60 - K) / 48_000, 87.181, 1e-3)
ok &= check("ring of 60 s at 192 kHz, 8 channels (MB)", next_pow2(11_520_000) * 8 * B / 1e6, 536.871, 1e-3)

print("5. a queue in RAM for disk stalls")
for fs, nch in [(48_000, 2), (192_000, 8)]:
    R = fs * nch * B
    for tq in (60, 600):
        print(f"  {fs / 1000:g} kHz x {nch} ch, T_q = {tq} s: M = R T_q = {R * tq / 1e6:.1f} MB")
ok &= check("queue of 60 s at 48 kHz stereo (MB)", 48_000 * 2 * B * 60 / 1e6, 23.04, 1e-9)
ok &= check("queue of 60 s at 192 kHz, 8 channels (MB)", 192_000 * 8 * B * 60 / 1e6, 368.64, 1e-9)

print("all checks passed" if ok else "SOME CHECKS FAILED")
