"""Checks of the calibration's calculations (frontend/scm_client/calibration.py; interfaces.md, Section 22) without the
engine or the browser: the conversions of the plan's Eqs. (75) to (79) against hand values, the Audio EQ Cookbook's
biquads at the points that define them, the curve and factor readers on REW's example file and on each separator and
comment style, the equaliser's target (normalised at f_cal, the range rules, the boost limit), and the equaliser itself
on smooth curves at 48 and 192 kHz: within its tolerance over the curve's range, 0 dB at f_cal, stable, within the 16
sections. Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/calibration_check.py"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scm_client import calibration as C  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.10g}, reference {reference:.10g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def db(h):
    return 20.0 * math.log10(abs(h))


print("1. Conversions (plan, Eqs. 75 to 79)")
check("dBV of a full-scale sine with K = 1 V/FS: 20 log10(1/sqrt 2)", C.dbv_offset(1.0), -3.010299957, 1e-9)
check("dBu of the same: -3.0103 + 2.2185", C.dbu_offset(1.0), -3.010299957 - 20 * math.log10(math.sqrt(0.6)), 1e-9)
check("K_out from 0.5 V rms for a peak of 0.5 FS: sqrt 2 x 0.5 / 0.5", C.k_output(0.5, 0.5), math.sqrt(2.0), 1e-12)
check("K_in from 0.5 V rms read as 0.25 FS rms", C.k_input(0.5, 0.25), 2.0, 1e-12)
check("L_FS from a 94 dB calibrator read at -36.99 dBFS", C.fs_spl_from_calibrator(94.0, -36.99), 130.99, 1e-9)
check("L_FS from S = 10 mV/Pa and K = 1 V/FS (130.97 dB)", C.fs_spl_from_sensitivity(1.0, 0.01),
      20 * math.log10((1 / math.sqrt(2)) / (0.01 * 20e-6)), 1e-9)

print("2. The Audio EQ Cookbook's biquads at the points that define them (48 kHz)")
fs = 48000.0
s = C.biquad("peak", 1000.0, 6.0, 1.0, fs)
check("peak: gain at f0 (dB)", db(C.response([s], [1000.0], fs)[0]), 6.0, 1e-9)
check("peak: gain at 1 Hz, far below (dB)", db(C.response([s], [1.0], fs)[0]), 0.0, 1e-4)
s = C.biquad("low_shelf", 200.0, -4.0, 0.707, fs)
check("low shelf: gain near dc (dB)", db(C.response([s], [0.01], fs)[0]), -4.0, 1e-6)
check("low shelf: gain at 0.45 fs (dB)", db(C.response([s], [0.45 * fs], fs)[0]), 0.0, 1e-3)
s = C.biquad("high_shelf", 8000.0, 3.0, 0.707, fs)
check("high shelf: gain at the Nyquist frequency (dB)", db(C.response([s], [fs / 2], fs)[0]), 3.0, 1e-9)
check("high shelf: gain near dc (dB)", db(C.response([s], [0.01], fs)[0]), 0.0, 1e-9)

print("3. Curves and factors read from text")
rew = """SPL Meter Calibration data
20 -15.38
50 -3.69
100 -1.34
200 -0.62
500 -0.26
1000 0.0
2000 1.80
5000 3.95
10000 -0.71
20000 -6.28
"""
c = C.read_curve(rew)
check("REW's example file: points", len(c["points"]), 10, 0)
check("its first gain (dB)", c["points"][0][1], -15.38, 0)
for text, name in (("* comment\n20, -1.5, 3\n1000, 0, 0\n", "commas with spaces and a phase column"),
                   ("\" quoted header\n20\t-1.5\n1000\t0\n", "tabs"),
                   ("# hash comment\n20;-1,5\n1000;0\n", "semicolons with decimal commas")):
    c = C.read_curve(text)
    check(f"{name}: the gain at 20 Hz (dB)", c["points"][0][1], -1.5, 0)
c = C.read_curve("Sensitivity -12.34 dBFS\n20 0\n1000 0\n")
check("a line 'Sensitivity -12.34 dBFS'", c["sensitivity_dbfs"], -12.34, 0)
c = C.read_curve('"Sens Factor =1.2345dB, SERNO: 7001234"\n20 0\n1000 0\n')
check("a line 'Sens Factor =1.2345dB'", c["sens_factor_db"], 1.2345, 0)
refused = 0
for bad in ("20 0\n", "1000 0\n20 1\n", "0 0\n1000 0\n"):
    try:
        C.read_curve(bad)
    except ValueError:
        refused += 1
check("refused: one point, falling frequencies, a frequency of 0 Hz", refused, 3, 0)
rows = C.read_factors("kind,channel,fs_sine_vrms\ninput,0,9.752\noutput,1,\n".replace("output,1,\n", "")
                      + "output,1,\n".replace("output,1,\n", ""))
check("fs_sine_vrms read as K = sqrt 2 x 9.752 V/FS", rows[0]["k_v_per_fs"], math.sqrt(2) * 9.752, 1e-12)
text = C.write_rows(C.FACTOR_COLUMNS, [{"kind": "output", "channel": 1, "k_v_per_fs": 2.5, "f_cal_hz": 1000.0}])
check("factors written and read back: K", C.read_factors(text)[0]["k_v_per_fs"], 2.5, 0)

print("4. The equaliser's target (Eq. 80)")
pts = [[20, -2.0], [50, -0.6], [100, -0.15], [1000, 0.4], [5000, 1.2], [10000, 3.0], [15000, 2.0], [20000, -1.0]]
t = C.target_db(pts, [1000.0, 10000.0, 100000.0, 5.0], 1000.0, "taper")
check("0 dB at f_cal", t[0], 0.0, 1e-12)
check("at 10 kHz: -(3.0 - 0.4) dB", t[1], -2.6, 1e-12)
check("taper: 0 dB far above the curve", t[2], 0.0, 1e-12)
check("taper: 0 dB far below the curve", t[3], 0.0, 1e-12)
t = C.target_db(pts, [100000.0, 5.0], 1000.0, "hold")
check("hold: the edge value above the curve, -(-1.0 - 0.4) dB", t[0], 1.4, 1e-12)
check("hold: the edge value below the curve, -(-2.0 - 0.4) dB", t[1], 2.4, 1e-12)
t = C.target_db(pts, [5.0], 1000.0, "hold", boost_limit_db=1.0)
check("a boost limit of 1 dB caps the hold's 2.4 dB", t[0], 1.0, 1e-12)

print("5. The equaliser on a smooth microphone-like curve, tolerance 0.1 dB")
for fs, rule in ((48000.0, "taper"), (192000.0, "taper"), (48000.0, "hold")):
    d = C.design_equaliser(pts, fs, 1000.0, rule, None, 0.1)
    n = len(d["sos"])
    print(f"   {fs:.0f} Hz, {rule}: {n} sections ({', '.join(d['kinds'])})")
    check(f"{fs:.0f} Hz, {rule}: largest error within the curve's range (dB)", d["max_error_db"], 0.0, 0.1)
    check(f"{fs:.0f} Hz, {rule}: 0 dB at f_cal", db(C.response(d["sos"], [1000.0], fs)[0]), 0.0, 1e-9)
    r = C.max_pole_radius(d["sos"])
    check(f"{fs:.0f} Hz, {rule}: every pole inside the unit circle (largest radius {r:.6f})", float(r < 1.0), 1.0, 0)
    check(f"{fs:.0f} Hz, {rule}: within the engine's 16 sections", min(n, 16), n, 0)
d = C.design_equaliser(pts, 48000.0, 1000.0, "hold", 1.0, 0.1)
over = float(np.max(d["realised_db"] - 1.0))
check("with a boost limit of 1 dB, the most the equaliser adds above 1 dB", max(over, 0.0), 0.0, 0.1)

print("6. REW's example file, a steep curve, with and without a boost limit of 6 dB, at 48 kHz")
pts_rew = C.read_curve(rew)["points"]
for limit in (None, 6.0):
    d = C.design_equaliser(pts_rew, 48000.0, 1000.0, "taper", limit, 0.1)
    print(f"   boost limit {limit}: {len(d['sos'])} sections, largest error {d['max_error_db']:.3f} dB")
    check(f"boost limit {limit}: 0 dB at f_cal", db(C.response(d["sos"], [1000.0], 48000.0)[0]), 0.0, 1e-9)
    r = C.max_pole_radius(d["sos"])
    check(f"boost limit {limit}: every pole inside the unit circle (largest radius {r:.6f})", float(r < 1.0), 1.0, 0)

print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
sys.exit(1 if FAILED else 0)
