"""Check runner for the numbers in framework_plan.md (instant; no measurement).

  1. Disk rate of a raw recording, R = N_ch b f_s, and the hours per terabyte.
  2. How long a plain WAV file can record before its 32-bit size fields overflow: T = 2^32 / R.
  3. Ring memory for a given duration, M = R T_ring.
  4. 24-bit converter codes stored as 32-bit floats: every integer of magnitude up to 2^24 is exact in float32
     (24-bit significand), so scaling the codes by 2^-23 loses nothing.
Each check prints value, reference, error and tolerance.
Run:  python framework_numbers.py
"""
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")


def check(name, value, ref, tol):
    err = abs(value - ref)
    print(f"  {'ok  ' if err <= tol else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, error {err:.2g}, "
          f"tolerance {tol:.2g}")
    return err <= tol


ok = True
fs, nch, b = 192_000, 2, 4
R = nch * b * fs
print(f"raw rate R = {nch} x {b} B x {fs} /s = {R} B/s = {R / 1e6:.3f} MB/s = {R * 3600 / 1e9:.2f} GB/h")
ok &= check("raw rate (MB/s)", R / 1e6, 1.536, 1e-9)
ok &= check("hours per terabyte", 1e12 / R / 3600, 180.845, 1e-3)
t_wav = 2 ** 32 / R
print(f"plain WAV limit T = 2^32 / R = {t_wav:.1f} s = {t_wav / 60:.1f} min")
ok &= check("WAV limit (min)", t_wav / 60, 46.603, 1e-3)
for t_ring in (2, 10, 60):
    print(f"ring of {t_ring:3d} s: {R * t_ring / 1e6:7.2f} MB")
ok &= check("ring of 10 s (MB)", R * 10 / 1e6, 15.36, 1e-9)

codes = np.arange(-2 ** 23, 2 ** 23, dtype=np.int64)
as_float = codes.astype(np.float32) * np.float32(2.0 ** -23)
back = np.round(as_float.astype(np.float64) * 2 ** 23).astype(np.int64)
ok &= check("24-bit codes not recovered exactly after float32 scaling (count)", float(np.count_nonzero(back != codes)),
            0.0, 0.0)
print(f"float32 significand bits (numpy): {np.finfo(np.float32).nmant + 1}")
print("all checks passed" if ok else "SOME CHECKS FAILED")
